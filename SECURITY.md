# Security

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private vulnerability reporting on this repository
(**Security → Report a vulnerability**). You should get an answer within a week.

If you find private data in the repository (a home path, IP address, email or token in `data/` or
`community/`), report it the same way, so it can be removed before it spreads further.

## What the tooling does

- **No network.** The scripts in `scripts/` use the Python standard library (plus matplotlib for
  `plot.py`) and make no network calls. `check_submission.py` and `plot.py` only read and write files
  inside the repository; `import_ailab.py` (maintainer only) also reads the lab export and runs its
  `prep.py check`.
- **Submissions are data, not code.** `check_submission.py` parses `llama-bench.json` and
  `system.toml`; it never runs anything from a submission folder.
- **CI on pull requests** runs on the `pull_request` event with a read-only token and no secrets, so
  a pull request that changes the scripts cannot write to the repository. Actions are pinned to
  commit SHAs.
- **Charts after a merge.** `update-charts.yml` runs only on `main`. The job that runs `plot.py` is read-only; a
  separate job with write access runs no repository code, copies only `README.md` and `plots/*.svg`, and opens a
  pull request for the maintainer to merge.
- **Leak checks.** `import_ailab.py` refuses an import that contains home paths, IP addresses,
  emails or tokens, and `check_submission.py` applies the same patterns to community submissions.
