#!/usr/bin/env python3
"""Validate community benchmark submissions.

A submission is a folder  community/<github-user>/<YYYY-MM-DD>_<label>/  containing:
  llama-bench.json   raw output of `llama-bench ... -o json`
  system.toml        machine description (see CONTRIBUTING.md)
  notes.md           optional: anything the numbers don't show

Usage:
  python3 scripts/check_submission.py                   # check every submission
  python3 scripts/check_submission.py community/u/run   # check one
  python3 scripts/check_submission.py PATH --fix        # strip folder paths from model_filename
Standard library only (Python 3.11+ for tomllib).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path, PureWindowsPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_ailab import ALLOW, DENY  # noqa: E402  (same leak patterns as the lab import)

ROOT = Path(__file__).resolve().parent.parent
COMMUNITY = ROOT / "community"
DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_[A-Za-z0-9._-]+$")
USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
REQUIRED_SYSTEM = {"machine": str, "apu": str, "ram_gb": int, "os": str, "kernel": str,
                   "backend": str, "backend_version": str}
BACKENDS = {"vulkan", "rocm"}
ROW_KEYS = ("build_commit", "model_filename", "model_type", "n_prompt", "n_gen", "avg_ts", "stddev_ts")
# plot.py copies these values into README.md as they are, so they must be plain text: no HTML, Markdown
# links or images, table pipes or URLs.
RENDERED_SYSTEM = ("machine", "backend_version")
RENDERED_ROW = ("model_filename", "model_type", "type_k")
PLAIN_RE = re.compile(r"[\w .,:;+\-/()=~%?'#]{0,120}")
URL_RE = re.compile(r"://|www\.", re.IGNORECASE)


def is_plain(value: object) -> bool:
    text = str(value)
    return bool(PLAIN_RE.fullmatch(text)) and not URL_RE.search(text)


def has_folder(row: dict) -> bool:
    """True if model_filename is a path, with / (Linux, macOS) or \\ (Windows) separators."""
    return bool(re.search(r"[\\/]", str(row.get("model_filename", ""))))


def check(sub: Path, fix: bool) -> list[str]:
    errs: list[str] = []
    rel = sub.relative_to(ROOT) if sub.is_relative_to(ROOT) else sub
    if not USER_RE.match(sub.parent.name):
        errs.append(f"{rel}: parent folder must be your GitHub username")
    if not DIR_RE.match(sub.name):
        errs.append(f"{rel}: folder name must be YYYY-MM-DD_<label> (letters, digits, . _ -)")
    allowed = {"llama-bench.json", "system.toml", "notes.md"}
    for f in sub.iterdir():
        if f.name not in allowed:
            errs.append(f"{rel}/{f.name}: unexpected file (allowed: {', '.join(sorted(allowed))})")

    sysf, benchf = sub / "system.toml", sub / "llama-bench.json"
    if not sysf.is_file():
        errs.append(f"{rel}: missing system.toml")
    else:
        try:
            system = tomllib.loads(sysf.read_text())
        except tomllib.TOMLDecodeError as exc:
            errs.append(f"{rel}/system.toml: {exc}")
            system = {}
        for k, t in REQUIRED_SYSTEM.items():
            if not isinstance(system.get(k), t) or system.get(k) in ("", 0):
                errs.append(f"{rel}/system.toml: '{k}' missing or not {t.__name__}")
        if system.get("backend") and system["backend"] not in BACKENDS:
            errs.append(f"{rel}/system.toml: backend must be one of {sorted(BACKENDS)}")
        for k in RENDERED_SYSTEM:
            if not is_plain(system.get(k, "")):
                errs.append(f"{rel}/system.toml: '{k}' must be plain text up to 120 characters "
                            f"(no HTML, Markdown or URLs): {system[k]!r}")

    if not benchf.is_file():
        errs.append(f"{rel}: missing llama-bench.json")
    else:
        try:
            rows = json.loads(benchf.read_text())
        except json.JSONDecodeError as exc:
            return errs + [f"{rel}/llama-bench.json: invalid JSON ({exc})"]
        if not isinstance(rows, list) or not rows:
            return errs + [f"{rel}/llama-bench.json: expected a non-empty list (use `-o json`)"]
        for i, r in enumerate(rows):
            missing = [k for k in ROW_KEYS if k not in r]
            if missing:
                errs.append(f"{rel}/llama-bench.json row {i}: missing {', '.join(missing)}")
        if fix and any(has_folder(r) for r in rows):
            for r in rows:
                # PureWindowsPath splits on both / and \, whatever system this runs on
                r["model_filename"] = PureWindowsPath(str(r.get("model_filename", ""))).name
            benchf.write_text(json.dumps(rows, indent=2) + "\n")
            print(f"fixed: model_filename reduced to the file name in {rel}/llama-bench.json")
        if any(has_folder(r) for r in rows):
            errs.append(f"{rel}/llama-bench.json: model_filename contains a folder path; run with --fix")
        for r in rows:
            for k in RENDERED_ROW:
                if k == "model_filename" and has_folder(r):
                    continue  # reported above
                if not is_plain(r.get(k, "")):
                    errs.append(f"{rel}/llama-bench.json: '{k}' must be plain text up to 120 characters "
                                f"(no HTML, Markdown or URLs): {r[k]!r}")

    for f in sorted(sub.iterdir()):
        if f.is_file():
            text = f.read_text(errors="replace")
            for name, pat in DENY.items():
                for m in re.finditer(pat, text):
                    if m.group(0) not in ALLOW:
                        errs.append(f"{rel}/{f.name}: possible {name}: {m.group(0)!r}")
    return errs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path, help="submission folders (default: all)")
    ap.add_argument("--fix", action="store_true", help="strip folder paths from model_filename")
    args = ap.parse_args()
    subs = [p.resolve() for p in args.paths] or sorted(p for p in COMMUNITY.glob("*/*") if p.is_dir())
    errs = []
    for sub in subs:
        if not sub.is_dir():
            errs.append(f"{sub}: not a folder")
            continue
        errs += check(sub, args.fix)
    errs = list(dict.fromkeys(errs))  # same hit on many rows -> report once
    for e in errs:
        print("ERROR:", e)
    print(f"checked {len(subs)} submission(s): {len(errs)} error(s)")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
