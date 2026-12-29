# Changelog

All notable changes to this repository are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the repository
uses [Semantic Versioning](https://semver.org/) as defined in [Versioning](#versioning) below.

## [Unreleased]

### Added
- Lab data 2026-12-28: 41 runs added: Muse Glimmer 1.5 30B (depth 4, llama-bench 1, quality 1, speed 4), NemoChonk-Nano-95B-A7B-Preview (depth 2, llama-bench 2, quality 1, speed 2), Qwen4-35B-A3B (depth 4, draft-ab 5, llama-bench 1, quality 10, speed 4).
- First community benchmarks, by grumpygeoffrey (#7): Qwen4-35B-A3B GSQ-RCO IQ3_XXS and Abliterated UD-Q4_K_XL on a
  GMKtec EVO-X2 (Windows 11, Vulkan), with a community table and chart in the README.
- CI previews the community table and charts on each submission, and after a merge opens a pull request with the
  redrawn charts and README.

### Changed
- Community table and chart: 64K and 128K columns; submissions with the same machine and settings share one row and line,
  and runs with a different setting are labelled with it.
- Charts use the Inter font from `assets/fonts/` and locked package versions (`scripts/plot.py.lock`), so they come out
  the same on every machine.
- Community table and chart: models are labelled by file name instead of llama-bench's `model_type`, which doesn't tell
  fine-tunes apart.
- README: a takeaway on the llama.cpp build of 2026-12-27, and a note that Qwen4-35B-A3B's drafting speeds use a local
  patch that is not in llama.cpp.

### Fixed
- `scripts/check_submission.py`: finds Windows paths (`C:\Users\<name>\...`), and `--fix` strips them. The lab import
  uses the same pattern.
- `scripts/check_submission.py`: rejects HTML, Markdown and URLs in the values that `scripts/plot.py` copies into the
  README (`machine`, `backend_version`, `model_filename`, `model_type`, `type_k`).

## [0.2.0] - 2026-12-22

### Added
- Quality suite v2 (lab data 2026-12-21/22): the 56 items rerun on the seven README models with one 32K-token limit
  per item instead of v1's 3–6K, same setups, builds and sampling. v1 runs are unchanged and now carry
  `suite_version: 1` and their limits (`caps`). New v2 metrics: score by token budget and by minutes, tokens per
  correct answer, items cut off while thinking (`data/README.md`).
- Chart "Quality vs. output budget", and a "Quality v2" column next to v1 in the overview table.
- Lab data 2026-12-20: 29 runs added: Inkling 2 Mini (depth 2, llama-bench 1, perplexity 1, quality 1, speed 2),
  Muse Glimmer 1.5 30B (depth 1, llama-bench 2, perplexity 1), NemoChonk-Nano-95B-A7B-Preview (depth 1,
  llama-bench 1, perplexity 1, quality 1, speed 4), Qwen4-35B-A3B (llama-bench 1, perplexity 1), gpt-oss-120b
  (depth 1, llama-bench 1, perplexity 1, quality 1, speed 4).
- README: "Key Takeaways", a description of the quality suite, a legend for every overview column, and a footnote
  on gpt-oss-120b's perplexity of 251.
- Overview table: a "+ spec. decoding" column with the fastest draft setup (same rule as the speculative decoding
  chart); † marks ~32K runs with speculative decoding.
- `CODE_OF_CONDUCT.md` (Contributor Covenant 2.0) and `SECURITY.md` (private reporting, what the tooling does).
- Issue chooser links: private security reports, submitting a benchmark, using the data, Discussions.
- README badges: submission check, version, code and data licenses.
- Dependabot proposes GitHub Actions updates monthly.
- `assets/social-preview.png` (and its HTML source): the repository's social preview card.

### Changed
- Overview table: "Server decode" is without speculative decoding; rows with the most measurements come first;
  one model file under two quant labels (Muse Glimmer, NemoChonk) is one row; model and quant in one column,
  shorter quant and backend names.
- "Quality vs. speed" chart shows suite v1 runs only.
- The project covers any Strix Halo machine: README, `CITATION.cff` and the suggested attribution no longer put
  96 GB in the title; the lab baseline stays a 96 GB Ryzen AI Max+ 395.
- Charts are drawn at README column width, in light and dark variants with transparent backgrounds,
  and the README picks one per GitHub theme. Each chart has a short caption.
- Speculative decoding chart: horizontal bars, one main quant per model and the fastest configuration
  per draft method, labelled with speedup over no draft, draft length and acceptance rate.
- README: "Updating the Data" replaced by "Using the Data" (files, a pandas example, redrawing charts);
  the import workflow moved to CONTRIBUTING.md under "For maintainers".
- Submission check CI: `actions/setup-python` v7.1.0 (Node 24) pinned to its commit SHA; superseded
  runs are cancelled, a 5-minute timeout, and it can be started by hand.

### Removed
- GitHub Sponsors: `.github/FUNDING.yml` and the README "Sponsoring" section, until a Sponsors
  profile exists.

## [0.1.0] - 2026-12-20

### Added
- Lab dataset: 192 runs (2026-11-21 to 2026-12-19) on a GMKtec EVO-X2 (Ryzen AI Max+ 395, 96 GB),
  schema `ailab.run/v1`: llama-bench, server speed and depth, quality, behaviour suite, perplexity
  and test-backend-ops suites.
- `scripts/import_ailab.py`: gated import from the lab pipeline (prep check, leak scan, schema check).
- `scripts/plot.py`: comparison charts (decode vs. depth, ROCm vs. Vulkan, speculative decoding,
  quality vs. speed, build progression) and the README overview table.
- Community benchmarks: `community/` submission format, `scripts/check_submission.py`, CI check,
  contributing guide, issue and PR templates.
- GitHub Sponsors funding link and `CITATION.cff`.
- Dual license: MIT for code, CC BY 4.0 for data and documentation.

---

## Versioning

The public interface of this repository is its **data formats and file layout**, plus the command-line
options of the scripts. Versions are git tags `vMAJOR.MINOR.PATCH`.

| Bump | When | Examples |
| :--- | :--- | :--- |
| **MAJOR** | Something that worked for a consumer of the data or a contributor stops working | new run schema (`ailab.run/v2`), files in `data/` renamed or removed, a community submission format that rejects existing submissions, a script option removed |
| **MINOR** | New data or capabilities, backward compatible | a data import with new runs or models, a new suite or metric (e.g. standard benchmark studies), new charts, new optional fields in `system.toml`, new script options |
| **PATCH** | Corrections that add nothing new | fixed setup mapping or labels, chart and doc fixes, re-import that only corrects existing runs |

While the version is `0.x`, MINOR releases may still include breaking changes; they are called out
under a **Changed** or **Removed** heading. Community submissions merged between releases go in the
next MINOR release.

### Releasing

1. Move the entries under `[Unreleased]` into a new `## [x.y.z] - YYYY-MM-DD` section.
2. Update `version` and `date-released` in `CITATION.cff`.
3. Commit, then `git tag -a vx.y.z -m "vx.y.z"` and `git push --follow-tags`.

[Unreleased]: https://github.com/cbonilla20/strix-halo-llm-bench/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/cbonilla20/strix-halo-llm-bench/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/cbonilla20/strix-halo-llm-bench/releases/tag/v0.1.0
