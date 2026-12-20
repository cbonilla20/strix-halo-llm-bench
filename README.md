# Strix Halo (96GB) Local LLM Benchmarks

Local LLM benchmarks from an **AMD Strix Halo (Ryzen AI Max+ 395 / 96GB unified memory)** AI lab, published with full provenance.

The goal is to go beyond cold `tok/s` numbers and measure what matters for daily workflows, especially **coding agents** and **long-context inference**:

- **Prompt processing** vs. **token generation**, synthetic (`llama-bench`) and end-to-end through `llama-server`
- **Context scaling** from an empty context up to 32K+ tokens
- **Backend and build comparisons**: ROCm vs. Vulkan, llama.cpp commits and PRs, KV cache quantization, ubatch size
- **Speculative decoding** (MTP, draft models) and its real acceptance rate
- **Quality**, not only speed: a 56-item quality suite, an agentic behaviour suite, perplexity and kernel correctness

---

## Hardware & Software Baseline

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
| Model | Quant | Backend | `tg128` | `tg128` @ 16K | `pp512` | Server decode | Decode @ ~32K | Quality | Perplexity |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Inkling 2 Mini | APEX-I-Compact | ROCm | — | — | — | 27.5 | — | — | — |
| Inkling 2 Mini | APEX-I-Quality | ROCm | 36.9 | 27.4 | 678.6 | 33.1 | 20.6 | 48/56 | 4.539 |
| Inkling 2 Mini | APEX-I-Quality | Vulkan (RADV) | 20.8 | 18.0 | — | 20.2 | — | — | — |
| Inkling 2 Mini | IQ4_NL | ROCm | — | — | — | 24.7 | — | — | — |
| Inkling 2 Mini | Q8_0 | ROCm | — | — | — | 21.2 | — | — | — |
| Inkling 2 Mini | UD-Q4_K_XL | ROCm | — | — | — | 20.4 | — | — | — |
| Inkling 2 Mini | UD-Q8_K_XL | ROCm | — | — | — | 14.4 | — | — | — |
| Muse Glimmer 1.5 30B | Q4_K (INT4 QAT, group 256) | ROCm | — | — | — | 44.2 | — | 48/56 | — |
| Qwen3.8-27B | Q6_K | ROCm | 9.1 | — | — | 16.8 | 14.8 | 48/56 | — |
| Qwen4-35B-A3B | UD-Q6_K_XL | ROCm | 40.7 | 36.4 | 1,014.6 | 59.5 | 46.5 | 48/56 | — |
| Swift-Qwen4-35B-A3B | Q6_K_XL | ROCm | — | — | — | 65.7 | — | 48/56 | — |
<!-- OVERVIEW:END -->

- `tg128` / `pp512`: `llama-bench` tokens/s (mean ± stddev), at depth 0 unless noted.
- **Server decode**: median decode speed through `llama-server` over code, prose and reasoning prompts after a ~10K prefill; includes speculative decoding when the setup uses it.
- **Decode @ ~32K**: server decode with a ~32K-token prompt.
- **Quality**: items passed out of 56. **Perplexity** is only comparable within the same model and window.

## Comparisons

![Decode speed vs. context depth](plots/tg-vs-depth.svg)

![ROCm vs. Vulkan](plots/rocm-vs-vulkan.svg)

![Speculative decoding](plots/spec-decoding.svg)

![Quality vs. speed](plots/quality-vs-speed.svg)

![llama.cpp build progression](plots/build-progression.svg)

## Community Benchmarks

Results from other Strix Halo machines, submitted through [`community/`](community/). They come from
different machines and setups, so they are kept apart from the lab data above.

<!-- COMMUNITY:START -->
*No community submissions yet. Have a Strix Halo? See [`CONTRIBUTING.md`](CONTRIBUTING.md) and be the first.*
<!-- COMMUNITY:END -->

---

## Methodology

1. **One pipeline, one format.** Every raw harness output (llama-bench, server speed/depth harnesses, quality suite, perplexity, test-backend-ops) is normalized in the lab repo into one record format, `ailab.run/v1`, and imported here unchanged. See [`data/README.md`](data/README.md).
2. **Provenance per run.** Each run points at a **setup** (model file and quant, llama.cpp commit, backend version, server flags) and a dated **hardware epoch** (GTT limit, kernel, firmware). `llama-bench` and stamped server runs record their own build; for older runs the mapping was reconstructed, and the `confidence` field says how far to trust it.
3. **No cherry-picking.** Superseded, partial and failed runs are kept in [`data/`](data/) with notes explaining why. Charts and the overview table use `ok` runs only.
4. **Scrubbed before import.** LAN addresses, home paths, user names and tokens are removed in the lab repo, then scanned again by [`scripts/import_ailab.py`](scripts/import_ailab.py) before anything lands here.
5. **Power numbers are SMU readings.** `power_mean` comes from the amdgpu hwmon sensor (what the SMU reports), not a wall meter.

---

## Updating the Data

Data is produced in the (private) lab repo and flows here in one direction:

```bash
# in the lab repo: rebuild and check the export
python3 publish-prep/prep.py all

# here: check and mirror into data/, then redraw
python3 scripts/import_ailab.py --dry-run     # checks + diff only
python3 scripts/import_ailab.py               # import into data/
uv run scripts/plot.py                        # plots/*.svg + the overview table above
```

`import_ailab.py` finds the export via `--source DIR`, `$AILAB_OUT`, or `../ai-lab/publish-prep/out`.
`import_ailab.py` needs only Python 3.10+; `plot.py` declares its one dependency (matplotlib) inline, so `uv run` handles it.

`data/`, `plots/` and the overview table between the `<!-- OVERVIEW -->` markers are generated: change the data or the scripts, not the output.
Hands-on impressions that numbers don't capture go in [`notes/real-world-usage.md`](notes/real-world-usage.md).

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
and **benchmarks from your own Strix Halo** (64 / 96 / 128 GB, any kernel, ROCm or Vulkan).
One `llama-bench` command plus a short `system.toml`; see [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Sponsoring

Benchmarks take machine time, power and a lot of rebuilding llama.cpp branches. If this data saved you
a purchase decision or a weekend of tuning, you can support it through
[GitHub Sponsors](https://github.com/sponsors/cbonilla20). Thank you!

---

## License

This repository uses a dual license:

- **Code & scripts** (`scripts/`): licensed under the [MIT License](LICENSE).
- **Benchmark data, results, and documentation** (`data/`, `community/`, `plots/`, `hardware/`, `notes/`, `README.md`): licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](LICENSE-DATA.md).

You are free to share, graph, and reference these benchmarks in articles, videos, or comparisons. Just include a link back to this repository.
