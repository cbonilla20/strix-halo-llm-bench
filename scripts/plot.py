# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.8"]
# ///
"""Comparison charts and the generated README sections, from data/ and community/.

Usage:  uv run scripts/plot.py

Writes every chart twice, plots/<name>.svg (light) and plots/<name>-dark.svg (dark), with
transparent backgrounds; the README picks one per GitHub theme via <picture>. Also rewrites the
README sections between the OVERVIEW, CHARTS and COMMUNITY markers.

Only runs with status "ok" are used. When several runs measured the same value for the same
setup, the most recent one wins.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import tomllib
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import MultipleLocator  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA, PLOTS, README, COMMUNITY = ROOT / "data", ROOT / "plots", ROOT / "README.md", ROOT / "community"

# Fonts come from the repo and package versions from plot.py.lock, so charts match on every machine and in CI.
for _font in sorted((ROOT / "assets" / "fonts").glob("*.ttf")):
    font_manager.fontManager.addfont(_font)

W = 8.6  # inches; at 72 pt/in this is ~826 px, the width of a GitHub README column, so nothing is scaled down

# Zarb palette (Deep Synth Slate, Clean Studio White, Electric Cyan, Warm Amber, Muted Slate) + tints,
# one variant per GitHub theme. Backgrounds are transparent so charts sit on the page colour.
THEMES = {
    "light": {"suffix": "", "ink": "#0F172A", "muted": "#64748B", "grid": "#E2E8F0",
              "series": ["#06B6D4", "#F59E0B", "#0F172A", "#64748B", "#0E7490", "#B45309", "#94A3B8", "#FCD34D"]},
    "dark": {"suffix": "-dark", "ink": "#F8FAFC", "muted": "#94A3B8", "grid": "#1E293B",
             "series": ["#06B6D4", "#F59E0B", "#F8FAFC", "#94A3B8", "#67E8F9", "#FCD34D", "#A5F3FC", "#FDE68A"]},
}
INK = MUTED = SUFFIX = ""
SERIES: list[str] = []

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


def apply_theme(name: str) -> None:
    global INK, MUTED, SUFFIX, SERIES
    t = THEMES[name]
    INK, MUTED, SUFFIX, SERIES = t["ink"], t["muted"], t["suffix"], t["series"]
    plt.rcParams.update({
        "font.family": ["Inter", "DejaVu Sans"], "font.size": 11,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.labelsize": 11,
        "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 9.5,
        "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK, "axes.titlecolor": INK,
        "xtick.color": MUTED, "ytick.color": MUTED, "legend.labelcolor": INK,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": t["grid"], "grid.linewidth": 0.8, "axes.axisbelow": True,
        "axes.prop_cycle": matplotlib.cycler(color=SERIES), "legend.frameon": False,
        "lines.linewidth": 2.2, "lines.markersize": 6,
        "svg.hashsalt": "strix-halo-llm-bench",  # stable SVG ids -> clean diffs
    })


# ----------------------------------------------------------------------------- data

def load():
    if not (DATA / "runs").is_dir():
        sys.exit("error: data/runs not found; run scripts/import_ailab.py first")
    setups = json.loads((DATA / "setups.json").read_text())
    runs = [json.loads(p.read_text()) for p in sorted((DATA / "runs").glob("*.json"))]
    return [r for r in runs if r["status"] == "ok"], setups


def meta(run, setups) -> dict:
    s = setups.get(run.get("setup_id") or "", {})
    m, e, srv = s.get("model", {}), s.get("engine", {}), s.get("server", {})
    # build tags are lab paths ("/opt/variants/pr32740", "worktrees/pr32740/build-vulkan"): keep the branch name
    tag = re.sub(r"^(/opt/variants/|worktrees/)", "", e.get("build_tag") or "").split("/build-")[0] or (e.get("commit") or "")[:7]
    return {"model": m.get("name", "unmapped"), "quant": m.get("quant", ""), "backend": e.get("backend", ""),
            "kv": srv.get("cache_k", ""), "commit": e.get("commit", ""), "tag": tag,
            "spec": (srv.get("spec") or {}).get("type", "") or "none", "setup": run.get("setup_id") or ""}


def latest(runs, setups, suite, key, pick):
    """{(row key, col key): (metric, meta)} keeping the most recent run per cell."""
    out, when = {}, {}
    for r in runs:
        if r["suite"] != suite:
            continue
        mt = meta(r, setups)
        for m in r["metrics"]:
            col = pick(m)
            if col is None:
                continue
            k = (key(r, mt), col)
            if k not in when or (r["date"], r["run_id"]) >= when[k]:
                out[k], when[k] = (m, mt), (r["date"], r["run_id"])
    return out


def mq(mt) -> str:
    return f"{mt['model']} · {mt['quant']}" if mt["quant"] else mt["model"]


def save(fig, name: str) -> str:
    PLOTS.mkdir(exist_ok=True)
    fig.savefig(PLOTS / f"{name}{SUFFIX}.svg", bbox_inches="tight", transparent=True, metadata={"Date": None})
    plt.close(fig)
    return name


def legend_right(ax, **kw):
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), **kw)


# ----------------------------------------------------------------------------- charts

def tg_depth(runs, setups):
    """llama-bench decode speed vs context depth: one panel per model, one line per setup (>= 3 depths)."""
    cells = latest(runs, setups, "llama-bench", key=lambda r, mt: r["setup_id"],
                   pick=lambda m: m.get("depth") or 0
                   if m["name"] == "decode_tps" and m.get("test") == "tg128" and not m.get("variant") else None)
    curves = defaultdict(dict)
    for (sid, depth), (m, mt) in cells.items():
        curves[sid][depth] = (m["value"], mt)
    by_model = defaultdict(list)
    for sid, pts in curves.items():
        if len(pts) >= 3:
            by_model[mq(next(iter(pts.values()))[1])].append((sid, pts))
    if not by_model:
        return None
    fig, axes = plt.subplots(len(by_model), 1, figsize=(W, 3.4 * len(by_model)), squeeze=False)
    fig.subplots_adjust(right=0.64, hspace=0.45)
    for ax, (model, lines) in zip(axes[:, 0], sorted(by_model.items())):
        for sid, pts in sorted(lines):
            xs = sorted(pts)
            mt = pts[xs[0]][1]
            ax.plot([x / 1024 for x in xs], [pts[x][0] for x in xs], marker="o",
                    ls="--" if mt["backend"].startswith("Vulkan") else "-",
                    label=f"{mt['tag']} · {mt['backend'].split(' ')[0]} · KV {mt['kv']}")
        ax.set(ylabel="tg128 (tok/s)", ylim=(0, None))
        ax.set_title(model, loc="left")
        legend_right(ax)
    axes[-1, 0].set_xlabel("context depth (K tokens)")
    return save(fig, "tg-vs-depth")


def backends(runs, setups):
    """ROCm vs Vulkan for the same model · quant, llama.cpp branch and KV type (llama-bench tg128 by depth)."""
    cells = latest(runs, setups, "llama-bench", key=lambda r, mt: (mq(mt), mt["tag"], mt["kv"], mt["backend"]),
                   pick=lambda m: m.get("depth") or 0
                   if m["name"] == "decode_tps" and m.get("test") == "tg128" and not m.get("variant") else None)
    groups = defaultdict(dict)
    for ((model, tag, kv, be), depth), (m, _) in cells.items():
        groups[(model, tag, kv)].setdefault(be, {})[depth] = m["value"]
    pairs = {k: v for k, v in groups.items() if len(v) >= 2}
    if not pairs:
        return None
    fig, axes = plt.subplots(1, len(pairs), figsize=(W, 3.6), squeeze=False, sharey=True)
    all_bes = sorted({be for v in pairs.values() for be in v})
    for ax, ((model, tag, kv), bes) in zip(axes[0], sorted(pairs.items())):
        depths = sorted(set.intersection(*(set(v) for v in bes.values())))
        w = 0.8 / len(bes)
        for i, (be, vals) in enumerate(sorted(bes.items())):
            bars = ax.bar([j + i * w for j in range(len(depths))], [vals[d] for d in depths], w,
                          color=SERIES[all_bes.index(be)])
            ax.bar_label(bars, fmt="%.1f", fontsize=9, color=INK, padding=2)
        ax.set_xticks([j + w * (len(bes) - 1) / 2 for j in range(len(depths))],
                      [f"{d // 1024}K" if d else "0" for d in depths])
        ax.set_title(f"{model}\nbranch {tag} · KV {kv}", fontsize=10.5)
        ax.set_xlabel("context depth")
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.12)
    axes[0, 0].set_ylabel("tg128 (tok/s)")
    fig.legend(handles=[Patch(color=SERIES[i], label=be) for i, be in enumerate(all_bes)],
               loc="upper center", bbox_to_anchor=(0.5, 1.07), ncol=len(all_bes))
    return save(fig, "rocm-vs-vulkan")


def spec_decoding(runs, setups):
    """Server decode with vs. without speculative decoding: one main quant per model, best config per method.

    A model shows only its quant with the most draft setups. Each draft method shows its fastest setup
    (latest run per setup). The no-draft baseline comes from the same llama.cpp build as the drafts when
    one was measured, otherwise from the no-draft run closest in time.
    """
    cells = latest(runs, setups, "speed", key=lambda r, mt: mt["setup"],
                   pick=lambda m: m["name"] if m["name"] in ("decode_tps_median", "draft_accept_rate")
                   and not m.get("prompt") else None)
    per = defaultdict(dict)  # setup -> {"tps", "acc", "mt", "date"}
    for (sid, name), (m, mt) in cells.items():
        per[sid]["tps" if name == "decode_tps_median" else "acc"] = m["value"]
        per[sid]["mt"] = mt
    for r in runs:
        if r["suite"] == "speed" and r.get("setup_id") in per:
            per[r["setup_id"]]["date"] = max(per[r["setup_id"]].get("date", ""), r["date"])
    by_mq = defaultdict(list)
    for sid, v in per.items():
        if "tps" in v:
            by_mq[(v["mt"]["model"], v["mt"]["quant"])].append(sid)

    rows = []  # (label, [(spec, tps, acc, n_max)])
    for model in sorted({m for m, _ in by_mq}):
        quants = {q: sids for (m, q), sids in by_mq.items() if m == model}
        n_spec = lambda q: sum(per[s]["mt"]["spec"] != "none" for s in quants[q])
        quant = max(quants, key=lambda q: (n_spec(q), len(quants[q])))
        sids = quants[quant]
        drafts = defaultdict(list)
        for s in sids:
            if per[s]["mt"]["spec"] != "none":
                drafts[per[s]["mt"]["spec"]].append(s)
        if not drafts:
            continue
        best = {spec: max(ss, key=lambda s: per[s]["tps"]) for spec, ss in drafts.items()}
        bars = []
        nones = [s for s in sids if per[s]["mt"]["spec"] == "none"]
        if nones:
            tags = {per[s]["mt"]["tag"] for s in best.values()}
            ref = max(per[s].get("date", "") for s in best.values())
            same = [s for s in nones if per[s]["mt"]["tag"] in tags]
            base = (max(same, key=lambda s: per[s].get("date", "")) if same else
                    min(nones, key=lambda s: abs(_days(per[s].get("date", "")) - _days(ref))))
            bars.append(("none", per[base]["tps"], None, None))
        for spec, s in sorted(best.items()):
            n = ((setups.get(s, {}).get("server") or {}).get("spec") or {}).get("n_max")
            bars.append((spec, per[s]["tps"], per[s].get("acc"), n))
        if len(bars) >= 2:
            rows.append((f"{model}\n{re.sub(r'\s*\(.*\)$', '', quant)}", bars))
    if not rows:
        return None

    specs = sorted({b[0] for _, bars in rows for b in bars}, key=lambda s: (s != "none", s))
    color = {s: SERIES[i % len(SERIES)] for i, s in enumerate(specs)}
    h = 0.8 / max(len(bars) for _, bars in rows)
    fig, ax = plt.subplots(figsize=(W, 0.55 + 0.42 * sum(len(b) for _, b in rows) + 0.25 * len(rows)))
    ticks, y = [], 0.0
    for label, bars in rows:
        ys = [y + k * h for k in range(len(bars))]
        ticks.append((sum(ys) / len(ys), label))
        base = bars[0][1] if bars[0][0] == "none" else None
        for yy, (spec, tps, acc, n) in zip(ys, bars):
            bar = ax.barh(yy, tps, h * 0.88, color=color[spec])
            extra = ", ".join(x for x in (f"×{tps / base:.2f}" if base and spec != "none" else "",
                                          f"n={n}" if n else "",
                                          f"{acc * 100:.0f}% accepted" if acc is not None else "") if x)
            ax.bar_label(bar, labels=[f"{tps:.0f}" + (f"  ({extra})" if extra else "")], fontsize=9, color=INK, padding=3)
        y = ys[-1] + h + 0.35
    ax.set_yticks([t for t, _ in ticks], [l for _, l in ticks], fontsize=9.5)
    ax.invert_yaxis()
    ax.set_xlabel("median decode through llama-server (tok/s)")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(b[1] for _, bars in rows for b in bars) * 1.38)
    ax.legend(handles=[Patch(color=color[s], label="no draft" if s == "none" else s.removeprefix("draft-"))
                       for s in specs], loc="lower left", bbox_to_anchor=(0, 1.01), ncol=len(specs),
              handlelength=1.2, columnspacing=1.2)
    return save(fig, "spec-decoding")


def _days(iso: str) -> float:
    try:
        return datetime.fromisoformat(iso).timestamp() / 86400
    except ValueError:
        return 0.0


def quality_speed(runs, setups):
    """Quality score vs. decode speed, both measured in the same quality-suite run (suite v1: many setups)."""
    pts = []
    for r in runs:
        if r["suite"] != "quality":
            continue
        ms = {m["name"]: m for m in r["metrics"] if not m.get("variant")}
        if "score" in ms and "decode_tps_median" in ms and ms["score"].get("suite_version", 1) == 1:
            pts.append((ms["decode_tps_median"]["value"], ms["score"]["value"], ms["score"].get("n"), meta(r, setups)))
    if not pts:
        return None
    fig, ax = plt.subplots(figsize=(W, 4.2))
    fig.subplots_adjust(right=0.66)
    colors = {m: SERIES[i % len(SERIES)] for i, m in enumerate(sorted({mq(p[3]) for p in pts}))}
    for i, (x, y, n, mt) in enumerate(sorted(pts, key=lambda p: (p[1], p[0]))):
        ax.scatter(x, y, s=70, color=colors[mq(mt)], edgecolor=INK, lw=0.6, zorder=3)
        ax.annotate(mt["setup"].split("/", 1)[-1], (x, y), xytext=(6, 6 if i % 2 else -12),
                    textcoords="offset points", fontsize=8, color=MUTED)
    for model, c in colors.items():
        ax.scatter([], [], s=70, color=c, edgecolor=INK, lw=0.6, label=model)
    n = pts[0][2]
    ax.set(xlabel="median decode during the suite (tok/s)", ylabel=f"items passed (of {n:g})" if n else "score")
    ax.margins(x=0.12, y=0.15)
    legend_right(ax)
    return save(fig, "quality-vs-speed")


def quality_budget(runs, setups):
    """Suite v2: items passed if the answer had to fit in N tokens (left) or N minutes on this machine (right).

    Exact, not re-run: generation is left to right, so an item passes at budget B iff it passed in B or fewer.
    One line per model (its latest v2 run).
    """
    best = {}
    for r in runs:
        if r["suite"] != "quality" or not any(m["name"] == "score" and not m.get("variant")
                                              and m.get("suite_version") == 2 for m in r["metrics"]):
            continue
        mt = meta(r, setups)
        if mt["model"] not in best or (r["date"], r["run_id"]) >= (best[mt["model"]][0]["date"], best[mt["model"]][0]["run_id"]):
            best[mt["model"]] = (r, mt)
    if not best:
        return None
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, 3.9), sharey=True)
    fig.subplots_adjust(wspace=0.08)
    markers = "osD^vPX*"
    n = 56
    for i, (model, (r, mt)) in enumerate(sorted(best.items(), key=lambda kv: kv[0].lower())):
        at = sorted((m["budget_tokens"], m["value"]) for m in r["metrics"] if m.get("variant") == "at_tokens")
        wm = sorted((m["within_min"], m["value"]) for m in r["metrics"] if m.get("variant") == "within_min")
        n = next((m.get("n") for m in r["metrics"] if m["name"] == "score" and not m.get("variant")), n)
        style = dict(color=SERIES[i % len(SERIES)], marker=markers[i % len(markers)], markersize=5, lw=1.8)
        a1.plot([t / 1024 for t, _ in at], [v for _, v in at], label=model, **style)
        a2.plot([t for t, _ in wm], [v for _, v in wm], **style)
    a1.axvspan(3, 6, color=MUTED, alpha=0.12, lw=0)
    a1.text(4.25, 0.03, "v1 limits", transform=a1.get_xaxis_transform(), ha="center", fontsize=8.5, color=MUTED)
    a1.set_xscale("log", base=2)
    a1.set_xticks([2, 4, 8, 16, 32], ["2K", "4K", "8K", "16K", "32K"])
    a1.set(xlabel="tokens per item, thinking included", ylabel=f"items passed (of {n:g})")
    a2.set_xscale("log")
    a2.set_xticks([0.5, 1, 2, 5, 10, 20, 40], ["0.5", "1", "2", "5", "10", "20", "40"])
    a2.set(xlabel="minutes per item, this machine")
    a1.set_ylim(min(30, a1.get_ylim()[0]), n + 1)
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, 1.1), ncol=4, handlelength=1.6, columnspacing=1.2)
    return save(fig, "quality-vs-budget")


def builds(runs, setups):
    """llama.cpp build progression on ROCm for the model with the most llama-bench setups."""
    wanted = {("decode_tps", "tg128", 0): "tg128", ("decode_tps", "tg128", 16384): "tg128 @ 16K",
              ("prefill_tps", "pp512", 0): "pp512", ("prefill_tps", "pp8192", 0): "pp8192"}
    cells = latest(runs, setups, "llama-bench", key=lambda r, mt: r["setup_id"],
                   pick=lambda m: wanted.get((m["name"], m.get("test"), m.get("depth") or 0))
                   if not m.get("variant") else None)
    first, per = {}, defaultdict(dict)
    for r in runs:  # order setups by their first llama-bench run
        if r["suite"] == "llama-bench" and r.get("setup_id"):
            first[r["setup_id"]] = min(first.get(r["setup_id"], r["date"]), r["date"])
    for (sid, col), (m, mt) in cells.items():
        if mt["backend"] == "ROCm":
            per[sid][col] = m["value"]
            per[sid]["_mt"] = mt
    by_model = defaultdict(list)
    for sid, v in per.items():
        by_model[mq(v["_mt"])].append(sid)
    if not by_model:
        return None
    model, sids = max(by_model.items(), key=lambda kv: len(kv[1]))
    sids = sorted(sids, key=lambda s: first.get(s, ""))
    if len(sids) < 3:
        return None
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(W, 6.2), sharex=True)
    fig.subplots_adjust(hspace=0.15)
    labels = [f"{per[s]['_mt']['tag']} · {per[s]['_mt']['kv']}\n{first.get(s, '')[5:10]}" for s in sids]
    for ax, cols, unit in ((a1, ["tg128", "tg128 @ 16K"], "decode"), (a2, ["pp512", "pp8192"], "prefill")):
        for c in cols:
            ax.plot(range(len(sids)), [per[s].get(c, float("nan")) for s in sids], marker="o", label=c)
        ax.set(ylabel=f"{unit} (tok/s)", ylim=(0, None))
        ax.legend(loc="lower right", ncol=2)
    a1.set_title(f"{model} · ROCm", loc="left")
    a2.set_xticks(range(len(sids)), labels, fontsize=8.5, rotation=40, ha="right")
    return save(fig, "build-progression")


CHARTS = [  # (function, title, caption)
    (tg_depth, "Decode speed vs. context depth",
     "`llama-bench` `tg128` as the context fills up, one line per llama.cpp build. Dashed lines are Vulkan. "
     "This is the curve a coding agent lives on: sessions quickly reach 16–32K tokens."),
    (backends, "ROCm vs. Vulkan",
     "Same model, llama.cpp branch and KV cache type; only the GPU backend changes."),
    (spec_decoding, "Speculative decoding",
     "Median decode through `llama-server` with no draft vs. the fastest configuration of each draft method, "
     "for one main quant per model. Labels give the speedup over no draft, the draft length (`n`) and the "
     "acceptance rate. The no-draft bar uses the same llama.cpp build as the drafts when it was measured, "
     "otherwise the closest run in time; every configuration is in `data/`."),
    (quality_budget, "Quality vs. output budget",
     "Quality suite v2 (32K-token limit per item): how many of the 56 items each model would pass if its answer, "
     "thinking included, had to fit in N tokens (left) or N minutes on this machine (right). Computed exactly from "
     "the same run. A curve that rises late means a model that is right but verbose; the shaded band is where "
     "suite v1 cut answers off."),
    (quality_speed, "Quality vs. speed",
     "Each point is one run of quality suite v1 (3–6K-token limits per item): items passed vs. decode speed "
     "measured in the same run. Most v1 misses were answers cut off by those limits; see the chart above."),
    (builds, "llama.cpp build progression",
     "The same model across llama.cpp builds and PR branches on ROCm, in the order they were tested (`MM-DD`). "
     "Gaps mean a build was not measured for that test."),
]


def picture(name: str, alt: str) -> str:
    return (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="plots/{name}-dark.svg">\n'
            f'  <img alt="{alt}" src="plots/{name}.svg">\n</picture>')


# ----------------------------------------------------------------------------- community

def load_community() -> list[dict]:
    """community/<user>/<date>_<label>/{llama-bench.json, system.toml}, already validated by check_submission.py."""
    subs = []
    for d in sorted(p for p in COMMUNITY.glob("*/*") if p.is_dir()):
        try:
            rows = json.loads((d / "llama-bench.json").read_text())
            system = tomllib.loads((d / "system.toml").read_text())
        except (OSError, ValueError) as exc:
            print(f"warning: skipping {d.relative_to(ROOT)}: {exc}", file=sys.stderr)
            continue
        cells = {}
        for r in rows:
            test = f"pp{r['n_prompt']}" if r["n_prompt"] and not r["n_gen"] else f"tg{r['n_gen']}"
            cells[(test, r.get("n_depth") or 0)] = r["avg_ts"]
        subs.append({"user": d.parent.name, "date": d.name[:10], "path": d.relative_to(ROOT).as_posix(),
                     "system": system, "row": rows[0], "cells": cells})
    return subs


def model_label(row) -> str:
    """Model file name without the shard and .gguf suffix: it tells fine-tunes and quants apart, and model_type doesn't."""
    return re.sub(r"(-\d{5}-of-\d{5})?\.gguf$", "", row["model_filename"], flags=re.IGNORECASE) or row["model_type"]


# llama-bench fields that hold a measurement; every other field is a setting
MEASURED = {"n_prompt", "n_gen", "n_depth", "test_time", "avg_ns", "stddev_ns", "avg_ts", "stddev_ts", "samples_ns", "samples_ts"}


def merge_community(subs) -> list[dict]:
    """Join submissions that only add depths: same user, machine and llama-bench settings. If a point was measured
    twice, the latest date wins. "variant" names the settings that differ from the same user's main run of that model."""
    groups = {}
    for s in sorted(subs, key=lambda s: (s["date"], s["path"])):
        settings = {k: v for k, v in s["row"].items() if k not in MEASURED}
        g = groups.setdefault(json.dumps([s["user"], s["system"], settings], sort_keys=True),
                              {**s, "settings": settings, "cells": {}, "paths": [], "variant": ""})
        g["cells"].update(s["cells"])
        g["paths"].append(s["path"])
        g["date"] = s["date"]
    by_model = defaultdict(list)
    for g in groups.values():
        by_model[(g["user"], model_label(g["row"]))].append(g)
    for same in by_model.values():
        main = max(same, key=lambda g: len(g["cells"]))
        a = {**main["system"], **main["settings"]}
        for g in same:
            b = {**g["system"], **g["settings"]}
            diff = [f"{k}={b.get(k, 'unset')}" for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
            # any field can end up here, so keep only characters that are plain text in Markdown
            g["variant"] = re.sub(r"[^\w .,=+-]", "", ", ".join(diff))[:80]
    return sorted(groups.values(), key=lambda g: (model_label(g["row"]).lower(), g["user"], g["variant"], g["date"]))


def community_label(g) -> str:
    return model_label(g["row"]) + (f" ({g['variant']})" if g["variant"] else "")


def community_chart(subs) -> str | None:
    # a single depth is only worth a point next to the main run it varies from
    n = lambda s: sum(t == "tg128" for t, _ in s["cells"])
    pts = [s for s in subs if n(s) >= 2 or (n(s) and s["variant"])]
    if not pts:
        return None
    fig, ax = plt.subplots(figsize=(W, 3.8))
    fig.subplots_adjust(right=0.6)
    for s in pts:
        xs = sorted(d for t, d in s["cells"] if t == "tg128")
        sy = s["system"]
        ax.plot([x / 1024 for x in xs], [s["cells"][("tg128", x)] for x in xs], marker="o",
                ls="--" if sy["backend"] == "vulkan" else "-",
                label=f"{s['user']} · {community_label(s)} · {sy['backend']} · {sy['ram_gb']} GB")
    top = max(v for s in pts for (t, _), v in s["cells"].items() if t == "tg128")
    ax.set(xlabel="context depth (K tokens)", ylabel="tg128 (tok/s)", ylim=(0, top * 1.08))  # room for the top marker
    deepest = max(d for s in pts for t, d in s["cells"] if t == "tg128") / 1024
    ax.xaxis.set_major_locator(MultipleLocator(32 if deepest > 64 else 8))
    legend_right(ax, fontsize=8.5)
    return save(fig, "community")


def community_section(subs, chart: str | None) -> str:
    if not subs:
        return ("*No community submissions yet. Have a Strix Halo? "
                "See [`CONTRIBUTING.md`](CONTRIBUTING.md) and be the first.*")
    lines = ([picture(chart, "Community decode speed vs. context depth"), ""] if chart else []) + [
        "| Contributor | Machine | RAM | Backend | Model | KV | `pp512` | `tg128` | `tg128` @ 16K | `tg128` @ 32K | "
        "`tg128` @ 64K | `tg128` @ 128K | Date |",
        "| :--- | :--- | ---: | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |"]
    for s in subs:
        sy, r, c = s["system"], s["row"], s["cells"]
        v = lambda k: f"{c[k]:,.1f}" if k in c else "—"
        more = "".join(f" [[{i}]]({p})" for i, p in enumerate(s["paths"][1:], 2))
        lines.append(f"| [{s['user']}]({s['paths'][0]}){more} | {sy['machine']} | {sy['ram_gb']} GB | "
                     f"{sy['backend']} ({sy['backend_version']}) | {community_label(s)} | {r.get('type_k', '')} | "
                     f"{v(('pp512', 0))} | {v(('tg128', 0))} | {v(('tg128', 16384))} | {v(('tg128', 32768))} | "
                     f"{v(('tg128', 65536))} | {v(('tg128', 131072))} | {s['date']} |")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- README sections

def overview(runs, setups) -> str:
    """One row per model · quant · backend. Speed cells keep the most recent run, except "+ spec. decoding",
    which keeps the fastest draft setup; "Server decode" is without a draft. A † marks a cell measured
    with speculative decoding."""
    def fmt(m):
        if m["name"] == "score":
            return f"{m['value']:g}/{m['n']:g}"
        if m["name"] == "perplexity":
            return f"{m['value']:.3f}"
        return f"{m['value']:,.1f}"
    bucket = lambda d: round((d or 0) / 16384) * 16
    server = lambda m: m["name"] == "decode_tps_median" and not m.get("prompt")
    # (header, suite, metric predicate, spec filter: None | "none" | "draft", "latest" | "max", mark spec with †)
    cols = [
        ("`tg128`", "llama-bench", lambda m: m["name"] == "decode_tps" and m.get("test") == "tg128" and not m.get("depth"), None, "latest", False),
        ("`tg128` @ 16K", "llama-bench", lambda m: m["name"] == "decode_tps" and m.get("test") == "tg128" and m.get("depth") == 16384, None, "latest", False),
        ("`pp512`", "llama-bench", lambda m: m["name"] == "prefill_tps" and m.get("test") == "pp512" and not m.get("depth"), None, "latest", False),
        ("Server decode", "speed", server, "none", "latest", False),
        ("+ spec. decoding", "speed", server, "draft", "max", False),
        ("Decode @ ~32K", "depth", lambda m: m["name"] == "decode_tps" and bucket(m.get("depth")) == 32, None, "latest", True),
        ("Quality v2", "quality", lambda m: m["name"] == "score" and not m.get("variant") and m.get("suite_version") == 2, None, "latest", False),
        ("v1", "quality", lambda m: m["name"] == "score" and not m.get("variant") and m.get("suite_version", 1) == 1, None, "latest", False),
        ("PPL", "perplexity", lambda m: m["name"] == "perplexity", None, "latest", False),
    ]
    short = lambda q: re.sub(r"\s*\(.*\)$", "", q)
    # one row per model · quant · backend; quant labels that name the same file ("Q4_K (INT4 QAT…)" and
    # "INT4-Q4_K (QAT codes…)") are merged under the longest short label; full names are in data/setups.json
    alias, by_file = {}, defaultdict(set)
    for st in setups.values():
        m = st.get("model") or {}
        if m.get("file") and m.get("quant"):
            by_file[(m.get("name"), m["file"].rsplit("/", 1)[-1])].add(short(m["quant"]))
    for (name, _), labels in by_file.items():
        canon = max(labels, key=lambda q: (len(q), q))
        for q in labels:
            if len(canon) > len(alias.get((name, q), "")):
                alias[(name, q)] = canon
    def row_key(r, mt):
        q = short(mt["quant"])
        return mt["model"], alias.get((mt["model"], q), q), mt["backend"].split(" ")[0]
    best = {}
    for r in runs:
        mt = meta(r, setups)
        k = row_key(r, mt)
        for i, (_, suite, pred, spec, mode, _) in enumerate(cols):
            if r["suite"] != suite or (spec == "none" and mt["spec"] != "none") or (spec == "draft" and mt["spec"] == "none"):
                continue
            for m in r["metrics"]:
                if not pred(m):
                    continue
                # "max" compares setups by their latest run, like the speculative decoding chart
                cell = (k, i, mt["setup"]) if mode == "max" else (k, i)
                rank = (r["date"], r["run_id"])
                if cell not in best or rank >= best[cell][0]:
                    best[cell] = (rank, m, mt)
    top = {}
    for (k, i, *_), (_, m, mt) in best.items():
        if (k, i) not in top or m["value"] > top[(k, i)][0]["value"]:
            top[(k, i)] = (m, mt)
    table = defaultdict(dict)
    for (k, i), (m, mt) in top.items():
        table[k][i] = fmt(m) + (" †" if cols[i][5] and mt["spec"] != "none" else "")
    lines = ["| Model · Quant | Backend | " + " | ".join(c[0] for c in cols) + " |",
             "| :--- | :--- |" + " ---: |" * len(cols)]
    # most complete rows first, so the first screen shows the models measured on every axis
    for k in sorted(table, key=lambda k: (-len(table[k]), k[0].lower(), k[1], k[2])):
        cells = " | ".join(table[k].get(i, "—") for i in range(len(cols)))
        lines.append(f"| {k[0]} · {k[1]} | {k[2]} | {cells} |")
    return "\n".join(lines)


def charts_section(made: list[tuple[str, str, str]]) -> str:
    return "\n\n".join(f"### {title}\n\n{picture(name, title)}\n\n{caption}" for name, title, caption in made)


def write_section(text: str, name: str, body: str) -> str:
    start, end = f"<!-- {name}:START -->", f"<!-- {name}:END -->"
    if start not in text or end not in text:
        sys.exit(f"error: README.md is missing {start} / {end}")
    head, rest = text.split(start, 1)
    return f"{head}{start}\n{body}\n{end}{rest.split(end, 1)[1]}"


def main() -> None:
    runs, setups = load()
    loaded = load_community()
    subs = merge_community(loaded)
    for old in PLOTS.glob("*.svg"):
        old.unlink()  # charts that no longer have data disappear
    made, chart = [], None
    for theme in THEMES:
        apply_theme(theme)
        made = [(name, title, cap) for f, title, cap in CHARTS if (name := f(runs, setups))]
        chart = community_chart(subs)
    text = write_section(README.read_text(), "OVERVIEW", overview(runs, setups))
    text = write_section(text, "CHARTS", charts_section(made))
    README.write_text(write_section(text, "COMMUNITY", community_section(subs, chart)))
    print(f"wrote {len(made) + bool(chart)} charts x {len(THEMES)} themes, README overview, charts and community "
          f"({len(loaded)} submissions, {len(subs)} rows)")


if __name__ == "__main__":
    main()
