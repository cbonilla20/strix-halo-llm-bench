#!/usr/bin/env python3
"""Import the published dataset from the ai-lab repo into data/.

The ai-lab repo normalizes and scrubs every raw benchmark into `publish-prep/out/`
(schema `ailab.run/v1`). This script mirrors the public part of it into `data/`:

    runs/*.json  runs.csv  metrics.csv  setups.json  hardware.json

`inventory.csv` and `skipped.txt` are internal bookkeeping and are never copied.

Gates, in order (any failure aborts before data/ is touched):
  1. `prep.py check` in the source repo (schema, setups, its own leak scan), if prep.py is found.
  2. A second, independent leak scan in this repo (see DENY below).
  3. Basic schema checks on every run record.

Afterwards, regenerate the charts and README table with `uv run scripts/plot.py`.

Usage:
  python3 scripts/import_ailab.py [--source DIR] [--dry-run] [--skip-check]
Source resolution: --source, then $AILAB_OUT, then ../ai-lab/publish-prep/out next to this repo.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA = REPO_ROOT / "data"
TOP_FILES = ["runs.csv", "metrics.csv", "setups.json", "hardware.json"]
SCHEMA = "ailab.run/v1"
STATUSES = {"ok", "superseded", "partial", "unmapped"}

# Second-line leak scan. Patterns are deliberately broad; add exact strings to ALLOW for false positives.
DENY = {
    "private IPv4": r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
    "home path": r"(?:/Users/|/home/|/var/home/)[^/\s\"<]+",
    "Windows home path": r"(?i:\\+Users[\\/]+)[^\\/\s\"<]+",  # \\+ : JSON doubles each backslash
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "HF token": r"\bhf_[A-Za-z0-9]{20,}",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{20,}",
    "API key": r"\bsk-[A-Za-z0-9_-]{20,}",
    "Slack token": r"\bxox[abposr]-[A-Za-z0-9-]{10,}",
    "MAC address": r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b",
}
ALLOW = {"alice@example.com", "bob@example.com", "user@example.com"}


def resolve_source(arg: str | None) -> Path:
    for cand in (arg, os.environ.get("AILAB_OUT"), REPO_ROOT.parent / "ai-lab" / "publish-prep" / "out"):
        if cand:
            p = Path(cand).expanduser().resolve()
            if p.is_dir():
                return p
            if cand == arg:
                sys.exit(f"error: --source {arg} is not a directory")
    sys.exit("error: ai-lab export not found; pass --source or set AILAB_OUT")


def run_prep_check(src: Path) -> None:
    prep = src.parent / "prep.py"
    if not prep.is_file():
        print("gate 1: prep.py not found next to the source, skipping (use the export's own check)")
        return
    print("gate 1: prep.py check ...")
    env = dict(os.environ, PREP_OUT=str(src))
    res = subprocess.run([sys.executable, str(prep), "check"], cwd=prep.parent, env=env,
                         capture_output=True, text=True)
    tail = (res.stdout + res.stderr).strip().splitlines()[-1:] or ["(no output)"]
    print(f"        {tail[0]}")
    if res.returncode != 0:
        print(res.stdout + res.stderr, file=sys.stderr)
        sys.exit("error: prep.py check failed; fix the export in ai-lab first")


def leak_scan(files: list[Path], src: Path) -> None:
    print(f"gate 2: leak scan over {len(files)} files ...")
    hits = []
    for f in files:
        text = f.read_text(errors="replace")
        for name, pat in DENY.items():
            for m in re.finditer(pat, text):
                if m.group(0) not in ALLOW:
                    hits.append(f"{name}: {m.group(0)!r} in {f.relative_to(src)}")
    if hits:
        print("\n".join(sorted(set(hits))[:50]), file=sys.stderr)
        sys.exit(f"error: {len(hits)} possible leaks; scrub them in ai-lab (or extend ALLOW if false positives)")
    print("        clean")


def schema_check(run_files: list[Path]) -> list[dict]:
    print(f"gate 3: schema check over {len(run_files)} runs ...")
    records, errs = [], []
    for f in run_files:
        try:
            d = json.loads(f.read_text())
        except json.JSONDecodeError as exc:
            errs.append(f"{f.name}: invalid JSON ({exc})")
            continue
        if d.get("schema") != SCHEMA:
            errs.append(f"{f.name}: schema {d.get('schema')!r}, expected {SCHEMA}")
        if d.get("status") not in STATUSES:
            errs.append(f"{f.name}: bad status {d.get('status')!r}")
        if d.get("run_id") != f.stem:
            errs.append(f"{f.name}: run_id {d.get('run_id')!r} does not match file name")
        records.append(d)
    if errs:
        print("\n".join(errs[:50]), file=sys.stderr)
        sys.exit(f"error: {len(errs)} schema problems")
    print("        ok")
    return records


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", help="ai-lab publish-prep/out directory")
    ap.add_argument("--dry-run", action="store_true", help="run the gates and show the diff, copy nothing")
    ap.add_argument("--skip-check", action="store_true", help="skip gate 1 (prep.py check)")
    args = ap.parse_args()

    src = resolve_source(args.source)
    missing = [f for f in TOP_FILES if not (src / f).is_file()] + ([] if (src / "runs").is_dir() else ["runs/"])
    if missing:
        sys.exit(f"error: source is missing {', '.join(missing)}; run `prep.py all` in ai-lab first")

    run_files = sorted((src / "runs").glob("*.json"))
    if not args.skip_check:
        run_prep_check(src)
    leak_scan([src / f for f in TOP_FILES] + run_files, src)
    records = schema_check(run_files)

    # diff against the current data/
    old = {p.name: sha256(p) for p in (DATA / "runs").glob("*.json")} if (DATA / "runs").is_dir() else {}
    new = {p.name: sha256(p) for p in run_files}
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(n for n in set(new) & set(old) if new[n] != old[n])
    print(f"diff: {len(added)} added, {len(changed)} changed, {len(removed)} removed, "
          f"{len(new) - len(added) - len(changed)} unchanged")
    for label, names in (("+", added), ("~", changed), ("-", removed)):
        for n in names[:20]:
            print(f"  {label} {n}")
        if len(names) > 20:
            print(f"  {label} ... and {len(names) - 20} more")

    if args.dry_run:
        print("dry run: nothing copied")
        return

    (DATA / "runs").mkdir(parents=True, exist_ok=True)
    for n in removed:
        (DATA / "runs" / n).unlink()
    for p in run_files:
        shutil.copy2(p, DATA / "runs" / p.name)
    for f in TOP_FILES:
        shutil.copy2(src / f, DATA / f)

    with (DATA / "runs.csv").open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    manifest = {
        "imported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "ai-lab publish-prep/out",
        "schema": SCHEMA,
        "runs": len(records),
        "by_suite_status": {f"{s}/{st}": n for (s, st), n in sorted(Counter((r["suite"], r["status"]) for r in rows).items())},
        "date_range": [min(r["date"] for r in rows), max(r["date"] for r in rows)] if rows else [],
        "sha256": {f: sha256(DATA / f) for f in TOP_FILES},
    }
    (DATA / "import.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"imported {len(records)} runs into {DATA.relative_to(REPO_ROOT)}/")
    print("next: uv run scripts/plot.py")


if __name__ == "__main__":
    main()
