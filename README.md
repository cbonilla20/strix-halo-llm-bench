# Strix Halo Local LLM Benchmarks

[![Check submissions](https://github.com/cbonilla20/strix-halo-llm-bench/actions/workflows/check-submissions.yml/badge.svg)](https://github.com/cbonilla20/strix-halo-llm-bench/actions/workflows/check-submissions.yml)
[![Version](https://img.shields.io/github/v/tag/cbonilla20/strix-halo-llm-bench?label=version&sort=semver)](CHANGELOG.md)
[![Code: MIT](https://img.shields.io/badge/code-MIT-blue)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)](LICENSE-DATA.md)

Local LLM benchmarks for **AMD Strix Halo** (Ryzen AI Max series, any memory size), published with full provenance.
The lab data comes from one 96 GB Ryzen AI Max+ 395 machine (baseline below); results from other
Strix Halo machines (32, 64 or 128 GB, other mini-PCs and laptops) are welcome in [Community Benchmarks](#community-benchmarks).

The goal is to go beyond cold `tok/s` numbers and measure what matters for daily workflows, especially **coding agents** and **long-context inference**:

- **Prompt processing** vs. **token generation**, synthetic (`llama-bench`) and end-to-end through `llama-server`
- **Context scaling** from an empty context up to 32K+ tokens
- **Backend and build comparisons**: ROCm vs. Vulkan, llama.cpp commits and PRs, KV cache quantization, ubatch size
- **Speculative decoding** (MTP, draft models) and its real acceptance rate
- **Quality**, not only speed: a [56-item quality suite](#the-quality-suite), an agentic behaviour suite, perplexity and kernel correctness

## Key Takeaways

*Lab data up to 2026-12-22, one 96 GB Ryzen AI Max+ 395. Numbers are decode tokens/s; details in the table and charts below.*

- **Speculative decoding is the biggest lever, but it depends on the model.** Muse Glimmer 1.5 30B goes from
  13.6 to 44.2 (×3.3, DFlash) and NemoChonk-Nano-95B from 29.0 to 38.0 (×1.3, MTP). gpt-oss-120b gains
  nothing with EAGLE3 (50.0 vs. 50.4), and on Inkling 2 Mini's UD quants a draft model is slower than none.
- **Most "wrong" answers were cut off, not wrong.** With room to finish (32K tokens per item), four of seven models
  pass all 56 items. What separates them is how much they think: NemoChonk-Nano-95B passes 53 within 4K tokens
  and 50 within a minute, while Qwen3.8-27B only reaches 56 when an item may take up to 40 minutes. Qwen4-35B-A3B and Swift-Qwen4
  answer fast but stop at 52 and 51.
- **For long-context coding agents**, Qwen4-35B-A3B is the fastest at ~32K tokens (46.5 with MTP).
  NemoChonk-Nano-95B gives up about a quarter of that speed (34.6 at ~32K) for 56/56 with the fewest tokens per
  correct answer (1,388).
- **The llama.cpp build matters more than the backend.** On the same build, ROCm beats Vulkan by about 20%
  through the server (24.7 vs. 20.9 on Inkling 2 Mini, master). A newer ROCm build adds about 40% on top (35.2).
- **Update 2026-12-28: a newer llama.cpp helps most with long prompts.** With master from 2026-12-27 plus three open PRs,
  prompt processing at 32K depth (`pp4096`, f16 KV) goes from 643 to 915 tokens/s on Qwen4-35B-A3B (+42%) and from 398 to
  482 on NemoChonk-Nano-95B (+21%), against builds one to two weeks older. Decode at that depth gains 13% and 4%.
  Muse Glimmer 1.5 30B changes by less than 2%.

---

## Lab Hardware & Software Baseline

More detail in [`hardware/system-profile.md`](hardware/system-profile.md); the dated host state each run ran under is in [`data/hardware.json`](data/hardware.json).

| Component | Configuration |
| :--- | :--- |
| **Machine** | GMKtec EVO-X2 |
| **APU** | AMD Ryzen AI Max+ 395 (Strix Halo), 16C/32T Zen 5 |
| **GPU** | AMD Radeon 8060S iGPU (RDNA 3.5, gfx1151, 40 CU) |
| **Memory** | 96 GB LPDDR5X-8000 unified, ~256 GB/s theoretical |
| **GTT limit** | 84 GiB since 2026-10-09 (46.5 GiB default before) |
| **Kernel parameters** | `amd_iommu=off ttm.pages_limit=22020096 amdgpu.gttsize=86016` |
| **OS & kernel** | Fedora 45, kernel 7.3.4; inference inside Fedora toolboxes |
| **Backends tested** | llama.cpp on ROCm 7.2.3 · Vulkan (RADV, Mesa 26.2.7) |

---

## Results Overview

One row per model · quant · backend. Each cell is the **most recent** `ok` run that measured it,
so cells in one row can come from different setups (build, flags). Every run, setup and metric is in [`data/`](data/).

<!-- OVERVIEW:START -->
| Model · Quant | Backend | `tg128` | `tg128` @ 16K | `pp512` | Server decode | + spec. decoding | Decode @ ~32K | Quality v2 | v1 | PPL |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gpt-oss-120b · MXFP4 | ROCm | 50.6 | 41.6 | 962.4 | 50.0 | 50.4 | 36.8 | 54/56 | 47/56 | 251.168 |
| Inkling 2 Mini · APEX-I-Quality | ROCm | 35.7 | 33.1 | 774.1 | 35.2 | 28.5 | 30.4 | 56/56 | 50/56 | 6.915 |
| Muse Glimmer 1.5 30B · INT4-Q4_K | ROCm | 13.6 | 13.2 | 407.3 | 13.6 | 44.6 | 28.4 † | 56/56 | 48/56 | 7.051 |
| NemoChonk-Nano-95B-A7B-Preview · MXFP4 (experts) + Q8_0 | ROCm | 30.7 | 29.3 | 723.8 | 29.0 | 40.7 | 35.6 † | 56/56 | 53/56 | 6.680 |
| Qwen4-35B-A3B · UD-Q6_K_XL | ROCm | 43.9 | 39.2 | 1,218.0 | — | 79.6 | 73.9 † | 51/56 | 48/56 | 7.142 |
| Qwen3.8-27B · Q6_K | ROCm | 9.1 | — | — | — | 16.9 | 14.8 † | 56/56 | 48/56 | — |
| Inkling 2 Mini · APEX-I-Quality | Vulkan | 20.8 | 18.0 | — | 20.2 | — | — | — | — | — |
| Swift-Qwen4-35B-A3B · Q6_K_XL | ROCm | — | — | — | — | 65.7 | — | 51/56 | 48/56 | — |
| Inkling 2 Mini · UD-Q4_K_XL | ROCm | — | — | — | 22.4 | 20.4 | — | — | — | — |
| Inkling 2 Mini · UD-Q8_K_XL | ROCm | — | — | — | 18.6 | 14.4 | — | — | — | — |
| Inkling 2 Mini · APEX-I-Compact | ROCm | — | — | — | 27.5 | — | — | — | — | — |
| Inkling 2 Mini · IQ4_NL | ROCm | — | — | — | 24.7 | — | — | — | — | — |
| Inkling 2 Mini · Q8_0 | ROCm | — | — | — | 21.2 | — | — | — | — | — |
<!-- OVERVIEW:END -->

- `tg128` / `pp512`: `llama-bench` tokens/s, at depth 0 unless noted (stddev and every repetition are in `data/`).
- **Server decode**: median decode speed through `llama-server` over code, prose and reasoning prompts after a ~10K prefill, without speculative decoding.
- **+ spec. decoding**: the same measurement with the fastest draft setup (MTP, EAGLE3, DFlash or a draft model); it can be
  faster than `tg128` because several tokens are accepted per step. Method, draft length and acceptance rate are in the
  [speculative decoding chart](#speculative-decoding). It can come from a different build than **Server decode**.
- **Decode @ ~32K**: server decode with a ~32K-token prompt; † marks runs with speculative decoding.
- **Qwen4-35B-A3B's 79.6 and 73.9 use a local patch that is not in llama.cpp**: its MTP head drafts from a fixed list of
  32,768 tokens instead of all 248,320, and the full model still checks every token. In a controlled test the patch alone
  gave +12%. Before it, on an older build, these two cells read 63.7 and 46.5. Its bar in the speculative decoding chart uses the patch too.
- **Quality v2**: items passed out of 56 with a 32K-token limit per item; **v1**: the same items with 3–6K-token limits,
  where most misses were cut-off answers. See [the quality suite](#the-quality-suite). **PPL** (perplexity) is only comparable within the same model and window.
- Rows with the most measurements come first; each cell is the most recent `ok` run of its kind.
- **gpt-oss-120b PPL (251)** is how the model behaves, not a broken run: gpt-oss is trained on its harmony chat
  format, so raw wikitext-2 scores badly. A Vulkan build gives the same result (441.7 ± 20.2 over 16 chunks vs. 436.3 at
  chunk 16 here), its sanity answers in the speed runs are correct and it scores 54/56 on quality v2. Don't compare
  it with other models' PPL.

## Comparisons

<!-- CHARTS:START -->
### Decode speed vs. context depth

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/tg-vs-depth-dark.svg">
  <img alt="Decode speed vs. context depth" src="plots/tg-vs-depth.svg">
</picture>

`llama-bench` `tg128` as the context fills up, one line per llama.cpp build. Dashed lines are Vulkan. This is the curve a coding agent lives on: sessions quickly reach 16–32K tokens.

### ROCm vs. Vulkan

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/rocm-vs-vulkan-dark.svg">
  <img alt="ROCm vs. Vulkan" src="plots/rocm-vs-vulkan.svg">
</picture>

Same model, llama.cpp branch and KV cache type; only the GPU backend changes.

### Speculative decoding

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/spec-decoding-dark.svg">
  <img alt="Speculative decoding" src="plots/spec-decoding.svg">
</picture>

Median decode through `llama-server` with no draft vs. the fastest configuration of each draft method, for one main quant per model. Labels give the speedup over no draft, the draft length (`n`) and the acceptance rate. The no-draft bar uses the same llama.cpp build as the drafts when it was measured, otherwise the closest run in time; every configuration is in `data/`.

### Quality vs. output budget

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/quality-vs-budget-dark.svg">
  <img alt="Quality vs. output budget" src="plots/quality-vs-budget.svg">
</picture>

Quality suite v2 (32K-token limit per item): how many of the 56 items each model would pass if its answer, thinking included, had to fit in N tokens (left) or N minutes on this machine (right). Computed exactly from the same run. A curve that rises late means a model that is right but verbose; the shaded band is where suite v1 cut answers off.

### Quality vs. speed

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/quality-vs-speed-dark.svg">
  <img alt="Quality vs. speed" src="plots/quality-vs-speed.svg">
</picture>

Each point is one run of quality suite v1 (3–6K-token limits per item): items passed vs. decode speed measured in the same run. Most v1 misses were answers cut off by those limits; see the chart above.

### llama.cpp build progression

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/build-progression-dark.svg">
  <img alt="llama.cpp build progression" src="plots/build-progression.svg">
</picture>

The same model across llama.cpp builds and PR branches on ROCm, in the order they were tested (`MM-DD`). Gaps mean a build was not measured for that test.
<!-- CHARTS:END -->

## Community Benchmarks

Results from other Strix Halo machines, any memory size and any brand, submitted through [`community/`](community/).
They come from different machines and setups, so they are kept apart from the lab data above.

<!-- COMMUNITY:START -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/community-dark.svg">
  <img alt="Community decode speed vs. context depth" src="plots/community.svg">
</picture>

| Contributor | Machine | RAM | Backend | Model | KV | `pp512` | `tg128` | `tg128` @ 16K | `tg128` @ 32K | Date |
| :--- | :--- | ---: | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| [grumpygeoffrey](community/grumpygeoffrey/2026-12-28_evo-x2-abliterated-vulkan) | GMKtec EVO-X2 | 128 GB | vulkan (AMD Radeon 8060S driver 32.0.31007.1017) | Qwen4-35B-A3B-Abliterated-UD-Q4_K_XL | q8_0 | 1,313.4 | 50.3 | 46.4 | 46.5 | 2026-12-28 |
| [grumpygeoffrey](community/grumpygeoffrey/2026-12-28_evo-x2-abliterated-vulkan-128k) | GMKtec EVO-X2 | 128 GB | vulkan (AMD Radeon 8060S driver 32.0.31007.1017) | Qwen4-35B-A3B-Abliterated-UD-Q4_K_XL | q8_0 | — | — | — | — | 2026-12-28 |
| [grumpygeoffrey](community/grumpygeoffrey/2026-12-28_evo-x2-abliterated-vulkan-64k) | GMKtec EVO-X2 | 128 GB | vulkan (AMD Radeon 8060S driver 32.0.31007.1017) | Qwen4-35B-A3B-Abliterated-UD-Q4_K_XL | q8_0 | — | — | — | — | 2026-12-28 |
| [grumpygeoffrey](community/grumpygeoffrey/2026-12-28_evo-x2-iq3-vulkan) | GMKtec EVO-X2 | 128 GB | vulkan (AMD Radeon 8060S driver 32.0.31007.1017) | Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS | q8_0 | 1,213.0 | 56.2 | 51.6 | 50.8 | 2026-12-28 |
| [grumpygeoffrey](community/grumpygeoffrey/2026-12-28_evo-x2-iq3-vulkan-128k-lazy) | GMKtec EVO-X2 | 128 GB | vulkan (AMD Radeon 8060S driver 32.0.31007.1017) | Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS | q8_0 | — | — | — | — | 2026-12-28 |
| [grumpygeoffrey](community/grumpygeoffrey/2026-12-28_evo-x2-iq3-vulkan-64k) | GMKtec EVO-X2 | 128 GB | vulkan (AMD Radeon 8060S driver 32.0.31007.1017) | Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS | q8_0 | — | — | — | — | 2026-12-28 |
<!-- COMMUNITY:END -->

---

## Methodology

1. **One pipeline, one format.** Every raw harness output (llama-bench, server speed/depth harnesses, quality suite, perplexity, test-backend-ops) is normalized in the lab repo into one record format, `ailab.run/v1`, and imported here unchanged. See [`data/README.md`](data/README.md).
2. **Provenance per run.** Each run points at a **setup** (model file and quant, llama.cpp commit, backend version, server flags) and a dated **hardware epoch** (GTT limit, kernel, firmware). `llama-bench` and stamped server runs record their own build; for older runs the mapping was reconstructed, and the `confidence` field says how far to trust it.
3. **No cherry-picking.** Superseded, partial and failed runs are kept in [`data/`](data/) with notes explaining why. Charts and the overview table use `ok` runs only.
4. **Scrubbed before import.** LAN addresses, home paths, user names and tokens are removed in the lab repo, then scanned again by [`scripts/import_ailab.py`](scripts/import_ailab.py) before anything lands here.
5. **Power numbers are SMU readings.** `power_mean` comes from the amdgpu hwmon sensor (what the SMU reports), not a wall meter.

### The quality suite

56 automatically graded items: **15 math** and **10 logic** (exact answer), **12 instruction following**
(IFEval-style format checks), **10 code** (the generated code is run and checked), **6 tool calling** (the expected tool
call with the expected arguments) and **3 long-context retrieval**. Every quality run in
[`data/runs/`](data/runs/) lists each item with its category, the start of the prompt, the expected and actual answer,
tokens/s, whether it was cut off, and the sampling settings. The full prompts are not published yet.

**Two versions.** *v1* gave each category its own output limit (3,000 to 6,000 tokens, thinking included), and a
reader pointed out that 43 of the 50 misses across the seven models in the table were answers cut off by that limit.
*v2* (2026-12-21) reruns the same 56 items on the same setups, builds and sampling settings with one limit of 32,768
tokens for every item. v2 runs also record the score the model would have reached at smaller token budgets and
within N minutes on this machine; these are exact, because an item passes at budget B only if its answer took B
tokens or fewer ([chart](#quality-vs-output-budget)). The v1 runs are kept unchanged in `data/`.

**How to read the scores.** One sample per item, so a v2 score is its own measurement, not v1 plus recovered
items: 4 v1 passes failed in v2 and 5 of the 7 v1 wrong answers passed. Scores for the same model on different builds
vary by up to 3 items (Inkling 2 Mini, v1: 48 to 51), so treat gaps of 1–3 items as noise. With four models at 56/56,
v2 no longer separates the strongest ones; the budget curves and tokens per correct answer do.

---

## Using the Data

All numbers are plain files, free to reuse under [CC BY 4.0](LICENSE-DATA.md):

- [`data/metrics.csv`](data/metrics.csv): one row per measured value, the easiest entry point for your own analysis.
- [`data/runs.csv`](data/runs.csv): one row per run, with model, quant, build, backend and status.
- [`data/runs/`](data/runs/): the full record of each run, including per-item detail and notes. Format in [`data/README.md`](data/README.md).
- [`data/setups.json`](data/setups.json): the exact model file, llama.cpp build and server flags behind each run.

```python
import pandas as pd

m = pd.read_csv("data/metrics.csv").merge(pd.read_csv("data/runs.csv")[["run_id", "status", "model", "quant", "backend"]], on="run_id")
m[(m.status == "ok") & (m.metric == "decode_tps") & (m.test == "tg128")].pivot_table(
    index=["model", "quant", "backend"], columns="depth", values="value", aggfunc="max")
```

To redraw the charts and tables above after changing the data or [`scripts/plot.py`](scripts/plot.py),
run `uv run scripts/plot.py` (package versions are locked in `scripts/plot.py.lock`). The data itself comes from the
maintainer's lab pipeline described under [Methodology](#methodology); hands-on impressions that numbers
don't capture live in [`notes/real-world-usage.md`](notes/real-world-usage.md).

---

## Roadmap

- **Standard benchmark studies** (planned, not started): measurements from established suites such as
  `lm-evaluation-harness` tasks (MMLU-Pro, GSM8K), code benchmarks (HumanEval+, LiveCodeBench) and
  agentic coding benchmarks (Aider Polyglot, SWE-bench Verified subsets), so the lab's own quality
  suite can be read against public numbers. They will arrive as new suites in the same run format,
  in a MINOR release.

## Versioning

Releases are git tags following [Semantic Versioning](https://semver.org/): MAJOR for breaking changes
to data formats or file layout, MINOR for new data, suites or charts, PATCH for corrections.
Details and history in [`CHANGELOG.md`](CHANGELOG.md); cite a specific version via [`CITATION.cff`](CITATION.cff).

## Contributing

Contributions are welcome: issues about numbers or charts, comparison requests, new charts,
and **benchmarks from your own Strix Halo** (32 / 64 / 96 / 128 GB, any kernel, ROCm or Vulkan).
One `llama-bench` command plus a short `system.toml`; see [`CONTRIBUTING.md`](CONTRIBUTING.md).
Questions, setup tips and quick results that aren't a full submission go in
[Discussions](https://github.com/cbonilla20/strix-halo-llm-bench/discussions).
Participation follows the [Code of Conduct](CODE_OF_CONDUCT.md); security issues and leaked private data
go to private reporting ([`SECURITY.md`](SECURITY.md)).

---

## License

This repository uses a dual license:

- **Code & scripts** (`scripts/`): licensed under the [MIT License](LICENSE).
- **Inter font** (`assets/fonts/`): licensed under the [SIL Open Font License 1.1](assets/fonts/LICENSE.txt).
- **Benchmark data, results, and documentation** (`data/`, `community/`, `plots/`, `hardware/`, `notes/`, `README.md`): licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](LICENSE-DATA.md).

You are free to share, graph, and reference these benchmarks in articles, videos, or comparisons. Just include a link back to this repository.
