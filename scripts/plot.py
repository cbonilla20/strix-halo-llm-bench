# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.8"]
# ///
"""Comparison charts and the README overview table, from data/ (ailab.run/v1).

Usage:  uv run scripts/plot.py            # writes plots/*.svg and the README overview table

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

ROOT = Path(__file__).resolve().parent.parent
DATA, PLOTS, README, COMMUNITY = ROOT / "data", ROOT / "plots", ROOT / "README.md", ROOT / "community"

# Zarb palette: Deep Synth Slate, Clean Studio White, Electric Cyan, Warm Amber, Muted Slate (+ tints)
INK, PAPER, MUTED = "#0F172A", "#F8FAFC", "#64748B"
SERIES = ["#06B6D4", "#F59E0B", "#0F172A", "#64748B", "#0E7490", "#B45309", "#67E8F9", "#FCD34D"]

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams.update({
    "font.family": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 10,
    "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.titleweight": "bold", "axes.titlesize": 12,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#E2E8F0", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.prop_cycle": matplotlib.cycler(color=SERIES), "legend.frameon": False,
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
            "kv": srv.get("cache_k", ""),
            "commit": e.get("commit", ""), "tag": tag, "spec": (srv.get("spec") or {}).get("type", "") or "none",
            "setup": run.get("setup_id") or ""}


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
    fig.savefig(PLOTS / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)
    return name


# ----------------------------------------------------------------------------- charts

def tg_depth(runs, setups):
    """llama-bench decode speed vs context depth: one line per setup with >= 3 depths."""
    cells = latest(runs, setups, "llama-bench", key=lambda r, mt: r["setup_id"],
                   pick=lambda m: m.get("depth") or 0
                   if m["name"] == "decode_tps" and m.get("test") == "tg128" and not m.get("variant") else None)
    curves = defaultdict(dict)
    for (sid, depth), (m, mt) in cells.items():
        curves[sid][depth] = (m["value"], mt)
    curves = {k: v for k, v in curves.items() if len(v) >= 3}
    by_model = defaultdict(list)
    for sid, pts in curves.items():
        by_model[mq(next(iter(pts.values()))[1])].append((sid, pts))
    if not by_model:
        return None
    fig, axes = plt.subplots(1, len(by_model), figsize=(6.2 * len(by_model), 4.4), squeeze=False)
    for ax, (model, lines) in zip(axes[0], sorted(by_model.items())):
        for sid, pts in sorted(lines):
            xs = sorted(pts)
            mt = pts[xs[0]][1]
            ax.plot([x / 1024 for x in xs], [pts[x][0] for x in xs], marker="o", lw=2,
                    ls="--" if mt["backend"].startswith("Vulkan") else "-",
                    label=f"{mt['tag']} · {mt['backend']} · KV {mt['kv']}")
        ax.set(title=model, xlabel="context depth (K tokens)", ylabel="tg128 (tok/s)", ylim=(0, None))
        ax.legend(fontsize=8)
    fig.suptitle("Decode speed vs. context depth (llama-bench)", fontweight="bold", x=0.01, ha="left")
    return save(fig, "tg-vs-depth")


def backends(runs, setups):
    """ROCm vs Vulkan for the same model · quant and build tag (llama-bench tg128 by depth)."""
    cells = latest(runs, setups, "llama-bench", key=lambda r, mt: (mq(mt), mt["tag"], mt["kv"], mt["backend"]),
                   pick=lambda m: m.get("depth") or 0
                   if m["name"] == "decode_tps" and m.get("test") == "tg128" and not m.get("variant") else None)
    groups = defaultdict(dict)  # (model, tag) -> backend -> {depth: value}
    for ((model, tag, kv, be), depth), (m, _) in cells.items():
        groups[(model, tag, kv)].setdefault(be, {})[depth] = m["value"]
    pairs = {k: v for k, v in groups.items() if len(v) >= 2}
    if not pairs:
        return None
    fig, axes = plt.subplots(1, len(pairs), figsize=(4.6 * len(pairs), 4), squeeze=False, sharey=True)
    for ax, ((model, tag, kv), bes) in zip(axes[0], sorted(pairs.items())):
        depths = sorted(set.intersection(*(set(v) for v in bes.values())))
        w = 0.8 / len(bes)
        for i, (be, vals) in enumerate(sorted(bes.items())):
            xs = [j + i * w for j in range(len(depths))]
            bars = ax.bar(xs, [vals[d] for d in depths], w, label=be, color=SERIES[i])
            ax.bar_label(bars, fmt="%.1f", fontsize=8, color=INK)
        ax.set_xticks([j + w * (len(bes) - 1) / 2 for j in range(len(depths))],
                      [f"{d // 1024}K" if d else "0" for d in depths])
        ax.set(title=f"{model}\nbuild {tag} · KV {kv}", xlabel="context depth", ylabel="tg128 (tok/s)")
        ax.title.set_fontsize(10)
        ax.margins(y=0.2)
        ax.legend(fontsize=8, ncol=2, loc="upper center")
    fig.suptitle("ROCm vs. Vulkan, same llama.cpp branch and KV type (llama-bench)", fontweight="bold", x=0.01, ha="left", y=1.08)
    return save(fig, "rocm-vs-vulkan")


def spec_decoding(runs, setups):
    """Server decode speed with vs. without speculative decoding, latest run per spec type."""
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
    fig, ax = plt.subplots(figsize=(max(7, 2.2 * len(models)), 4.4))
    w = 0.8 / len(specs)
    names = sorted(models)
    for i, spec in enumerate(specs):
        xs, ys, labels = [], [], []
        for j, model in enumerate(names):
            if spec in models[model]:
                v = models[model][spec]
                xs.append(j + i * w)
                ys.append(v.get("decode_tps_median", 0))
                acc = v.get("draft_accept_rate")
                labels.append(f"{ys[-1]:.0f}" + (f"\n{acc * 100:.0f}% acc" if acc is not None else ""))
        bars = ax.bar(xs, ys, w, label="no draft" if spec == "none" else spec.removeprefix("draft-"), color=SERIES[i % len(SERIES)])
        ax.bar_label(bars, labels=labels, fontsize=7, color=INK)
    ax.set_xticks([j + w * (len(specs) - 1) / 2 for j in range(len(names))],
                  [n.replace(" · ", "\n", 1) for n in names], fontsize=8)
    ax.set(ylabel="median decode (tok/s)", title="Speculative decoding through llama-server (speed suite)")
    ax.legend(fontsize=8, ncol=len(specs), loc="upper left")
    ax.margins(y=0.18)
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
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    colors = {m: SERIES[i % len(SERIES)] for i, m in enumerate(sorted({mq(p[3]) for p in pts}))}
    for i, (x, y, n, mt) in enumerate(sorted(pts, key=lambda p: (p[1], p[0]))):
        ax.scatter(x, y, s=60, color=colors[mq(mt)], edgecolor=INK, lw=0.6, zorder=3)
        ax.annotate(mt["setup"].split("/", 1)[-1], (x, y), xytext=(6, 6 if i % 2 else -11),
                    textcoords="offset points", fontsize=7, color=MUTED)
    for model, c in colors.items():
        ax.scatter([], [], color=c, edgecolor=INK, lw=0.6, label=model)
    n = pts[0][2]
    ax.set(xlabel="median decode during the suite (tok/s)", ylabel=f"items passed (of {n:g})" if n else "score",
           title="Quality vs. speed (quality suite)")
    ax.margins(x=0.12, y=0.12)
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.02, 0.5))
    return save(fig, "quality-vs-speed")


def builds(runs, setups):
    """llama.cpp build progression on ROCm for the model with the most llama-bench setups."""
    wanted = {("decode_tps", "tg128", 0): "tg128", ("decode_tps", "tg128", 16384): "tg128 @ 16K",
              ("prefill_tps", "pp512", 0): "pp512", ("prefill_tps", "pp8192", 0): "pp8192"}
    cells = latest(runs, setups, "llama-bench", key=lambda r, mt: r["setup_id"],
                   pick=lambda m: wanted.get((m["name"], m.get("test"), m.get("depth") or 0))
                   if not m.get("variant") else None)
    per = defaultdict(dict)
    first = {}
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
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.4))
    labels = [f"{per[s]['_mt']['tag']} · {per[s]['_mt']['kv']}\n{first.get(s, '')[:10]}" for s in sids]
    for ax, cols, unit in ((a1, ["tg128", "tg128 @ 16K"], "decode"), (a2, ["pp512", "pp8192"], "prefill")):
        for c in cols:
            ys = [per[s].get(c) for s in sids]
            ax.plot(range(len(sids)), [y if y is not None else float("nan") for y in ys], marker="o", lw=2, label=c)
        ax.set_xticks(range(len(sids)), labels, fontsize=7, rotation=45, ha="right")
        ax.set(ylabel=f"{unit} (tok/s)", ylim=(0, None))
        ax.legend(fontsize=8)
    fig.suptitle(f"llama.cpp builds on ROCm: {model} (llama-bench)", fontweight="bold", x=0.01, ha="left")
    return save(fig, "build-progression")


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
    fig, ax = plt.subplots(figsize=(8, 4.4))
    for s in pts:
        xs = sorted(d for t, d in s["cells"] if t == "tg128")
        sy = s["system"]
        ax.plot([x / 1024 for x in xs], [s["cells"][("tg128", x)] for x in xs], marker="o", lw=2,
                ls="--" if sy["backend"] == "vulkan" else "-",
                label=f"{s['user']} · {s['row']['model_type']} · {sy['backend']} · {sy['ram_gb']} GB")
    ax.set(xlabel="context depth (K tokens)", ylabel="tg128 (tok/s)", ylim=(0, None),
           title="Community: decode speed vs. context depth (llama-bench)")
    ax.legend(fontsize=7, loc="center left", bbox_to_anchor=(1.02, 0.5))
    return save(fig, "community")


def community_section(subs) -> str:
    chart = community_chart(subs)
    if not chart:
        (PLOTS / "community.svg").unlink(missing_ok=True)
    if not subs:
        return ("*No community submissions yet. Have a Strix Halo? "
                "See [`CONTRIBUTING.md`](CONTRIBUTING.md) and be the first.*")
    lines = ([f"![Community submissions](plots/{chart}.svg)", ""] if chart else []) + [
        "| Contributor | Machine | RAM | Backend | Model | KV | `pp512` | `tg128` | `tg128` @ 16K | `tg128` @ 32K | Date |",
        "| :--- | :--- | ---: | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |"]
    for s in sorted(subs, key=lambda s: (s["row"]["model_type"], s["user"], s["date"])):
        sy, r, c = s["system"], s["row"], s["cells"]
        v = lambda k: f"{c[k]:,.1f}" if k in c else "—"
        lines.append(f"| [{s['user']}]({s['path']}) | {sy['machine']} | {sy['ram_gb']} GB | "
                     f"{sy['backend']} ({sy['backend_version']}) | {r['model_type']} | {r.get('type_k', '')} | "
                     f"{v(('pp512', 0))} | {v(('tg128', 0))} | {v(('tg128', 16384))} | {v(('tg128', 32768))} | {s['date']} |")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- README table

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
        ("Perplexity", "perplexity", lambda m: m["name"] == "perplexity"),
    ]
    row_key = lambda r, mt: (mt["model"], mt["quant"], mt["backend"])
    table = defaultdict(dict)
    for i, (_, suite, pred) in enumerate(cols):
        for (k, _), (m, _) in latest(runs, setups, suite, row_key, lambda m: 0 if pred(m) else None).items():
            table[k][i] = fmt(m)
    lines = ["| Model | Quant | Backend | " + " | ".join(c[0] for c in cols) + " |",
             "| :--- | :--- | :--- |" + " ---: |" * len(cols)]
    for k in sorted(table):
        lines.append("| " + " | ".join(k) + " | " + " | ".join(table[k].get(i, "—") for i in range(len(cols))) + " |")
    return "\n".join(lines)


def write_section(text: str, name: str, body: str) -> str:
    start, end = f"<!-- {name}:START -->", f"<!-- {name}:END -->"
    if start not in text or end not in text:
        sys.exit(f"error: README.md is missing {start} / {end}")
    head, rest = text.split(start, 1)
    return f"{head}{start}\n{body}\n{end}{rest.split(end, 1)[1]}"


def main() -> None:
    runs, setups = load()
    made = [n for n in (f(runs, setups) for f in (tg_depth, backends, spec_decoding, quality_speed, builds)) if n]
    subs = load_community()
    text = write_section(README.read_text(), "OVERVIEW", overview(runs, setups))
    README.write_text(write_section(text, "COMMUNITY", community_section(subs)))
    print(f"wrote plots/{{{','.join(made)}}}.svg, README overview and community ({len(subs)} submissions)")


if __name__ == "__main__":
    main()
