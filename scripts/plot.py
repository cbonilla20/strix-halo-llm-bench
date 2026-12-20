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
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA, PLOTS, README, COMMUNITY = ROOT / "data", ROOT / "plots", ROOT / "README.md", ROOT / "community"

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
        "font.family": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 11,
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
    """Server decode speed with vs. without speculative decoding, latest run per draft method."""
    cells = latest(runs, setups, "speed", key=lambda r, mt: (mq(mt), mt["spec"]),
                   pick=lambda m: m["name"] if m["name"] in ("decode_tps_median", "draft_accept_rate")
                   and not m.get("prompt") else None)
    models = defaultdict(dict)
    for ((model, spec), name), (m, _) in cells.items():
        models[model].setdefault(spec, {})[name] = m["value"]
    models = {k: v for k, v in models.items() if len(v) >= 2}
    if not models:
        return None
    specs = sorted({s for v in models.values() for s in v}, key=lambda s: (s != "none", s))
    color = {s: SERIES[i % len(SERIES)] for i, s in enumerate(specs)}
    names = sorted(models)
    fig, ax = plt.subplots(figsize=(W, 4.2))
    w = 0.36
    for j, model in enumerate(names):
        present = sorted(models[model], key=specs.index)  # only the methods this model has, side by side
        for k, spec in enumerate(present):
            v = models[model][spec]
            x = j + (k - (len(present) - 1) / 2) * w
            bar = ax.bar(x, v.get("decode_tps_median", 0), w * 0.92, color=color[spec])
            acc = v.get("draft_accept_rate")
            ax.bar_label(bar, labels=[f"{v.get('decode_tps_median', 0):.0f}" + (f"\n{acc * 100:.0f}%" if acc is not None else "")],
                         fontsize=9, color=INK, padding=2)
    ax.set_xticks(range(len(names)), [n.replace(" · ", "\n", 1) for n in names], fontsize=9)
    ax.set_ylabel("median decode (tok/s)")
    ax.grid(axis="x", visible=False)
    ax.margins(y=0.2)
    ax.legend(handles=[Patch(color=color[s], label="no draft" if s == "none" else s.removeprefix("draft-"))
                       for s in specs], loc="upper left", ncol=len(specs))
    return save(fig, "spec-decoding")


def quality_speed(runs, setups):
    """Quality score vs. decode speed, both measured in the same quality-suite run."""
    pts = []
    for r in runs:
        if r["suite"] != "quality":
            continue
        ms = {m["name"]: m for m in r["metrics"] if not m.get("variant")}
        if "score" in ms and "decode_tps_median" in ms:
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
     "Median decode through `llama-server` without a draft vs. each draft method. "
     "The second number on a bar is the draft acceptance rate."),
    (quality_speed, "Quality vs. speed",
     "Each point is one run of the 56-item quality suite: items passed vs. decode speed measured in the same run."),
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


def community_chart(subs) -> str | None:
    pts = [s for s in subs if sum(t == "tg128" for t, _ in s["cells"]) >= 2]
    if not pts:
        return None
    fig, ax = plt.subplots(figsize=(W, 3.8))
    fig.subplots_adjust(right=0.6)
    for s in pts:
        xs = sorted(d for t, d in s["cells"] if t == "tg128")
        sy = s["system"]
        ax.plot([x / 1024 for x in xs], [s["cells"][("tg128", x)] for x in xs], marker="o",
                ls="--" if sy["backend"] == "vulkan" else "-",
                label=f"{s['user']} · {s['row']['model_type']} · {sy['backend']} · {sy['ram_gb']} GB")
    ax.set(xlabel="context depth (K tokens)", ylabel="tg128 (tok/s)", ylim=(0, None))
    legend_right(ax, fontsize=8.5)
    return save(fig, "community")


def community_section(subs, chart: str | None) -> str:
    if not subs:
        return ("*No community submissions yet. Have a Strix Halo? "
                "See [`CONTRIBUTING.md`](CONTRIBUTING.md) and be the first.*")
    lines = ([picture(chart, "Community decode speed vs. context depth"), ""] if chart else []) + [
        "| Contributor | Machine | RAM | Backend | Model | KV | `pp512` | `tg128` | `tg128` @ 16K | `tg128` @ 32K | Date |",
        "| :--- | :--- | ---: | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |"]
    for s in sorted(subs, key=lambda s: (s["row"]["model_type"], s["user"], s["date"])):
        sy, r, c = s["system"], s["row"], s["cells"]
        v = lambda k: f"{c[k]:,.1f}" if k in c else "—"
        lines.append(f"| [{s['user']}]({s['path']}) | {sy['machine']} | {sy['ram_gb']} GB | "
                     f"{sy['backend']} ({sy['backend_version']}) | {r['model_type']} | {r.get('type_k', '')} | "
                     f"{v(('pp512', 0))} | {v(('tg128', 0))} | {v(('tg128', 16384))} | {v(('tg128', 32768))} | {s['date']} |")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- README sections

def overview(runs, setups) -> str:
    def fmt(m):
        if m["name"] == "score":
            return f"{m['value']:g}/{m['n']:g}"
        if m["name"] == "perplexity":
            return f"{m['value']:.3f}"
        return f"{m['value']:,.1f}"
    bucket = lambda d: round((d or 0) / 16384) * 16
    cols = [
        ("`tg128`", "llama-bench", lambda m: m["name"] == "decode_tps" and m.get("test") == "tg128" and not m.get("depth")),
        ("`tg128` @ 16K", "llama-bench", lambda m: m["name"] == "decode_tps" and m.get("test") == "tg128" and m.get("depth") == 16384),
        ("`pp512`", "llama-bench", lambda m: m["name"] == "prefill_tps" and m.get("test") == "pp512" and not m.get("depth")),
        ("Server decode", "speed", lambda m: m["name"] == "decode_tps_median" and not m.get("prompt")),
        ("Decode @ ~32K", "depth", lambda m: m["name"] == "decode_tps" and bucket(m.get("depth")) == 32),
        ("Quality", "quality", lambda m: m["name"] == "score" and not m.get("variant")),
        ("PPL", "perplexity", lambda m: m["name"] == "perplexity"),
    ]
    # short labels keep the table narrow: "Q4_K (INT4 QAT, group 256)" -> "Q4_K", "Vulkan (RADV)" -> "Vulkan";
    # the full names are in data/setups.json
    row_key = lambda r, mt: (mt["model"], re.sub(r"\s*\(.*\)$", "", mt["quant"]), mt["backend"].split(" ")[0])
    table = defaultdict(dict)
    for i, (_, suite, pred) in enumerate(cols):
        for (k, _), (m, _) in latest(runs, setups, suite, row_key, lambda m: 0 if pred(m) else None).items():
            table[k][i] = fmt(m)
    lines = ["| Model · Quant | Backend | " + " | ".join(c[0] for c in cols) + " |",
             "| :--- | :--- |" + " ---: |" * len(cols)]
    for model, quant, backend in sorted(table):
        cells = " | ".join(table[(model, quant, backend)].get(i, "—") for i in range(len(cols)))
        lines.append(f"| {model} · {quant} | {backend} | {cells} |")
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
    subs = load_community()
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
          f"({len(subs)} submissions)")


if __name__ == "__main__":
    main()
