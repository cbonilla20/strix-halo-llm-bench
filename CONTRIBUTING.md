# Contributing

Thanks for helping. Useful contributions, from quickest to most involved:

- **Issues**: wrong numbers, unclear charts, a comparison you'd like to see.
- **Code and docs**: fixes and new charts in [`scripts/plot.py`](scripts/plot.py) (one function per chart). Keep the tooling small: standard library, plus matplotlib for plots.
- **Benchmarks from your own Strix Halo**: see below. These go in [`community/`](community/).

The lab data in `data/` is imported from the maintainer's lab pipeline and is not edited by hand,
so please don't open PRs that change it. Open an issue instead.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report security issues, or private data
you spot in the repository, privately as described in [`SECURITY.md`](SECURITY.md), not in an issue.

## Submitting a benchmark

### 1. Run llama-bench

Use a recent [llama.cpp](https://github.com/ggml-org/llama.cpp) build, Vulkan or ROCm (HIP). This is the
standard sweep, matching the lab runs: prompt processing and generation at 0 / 8K / 16K / 32K context.

```bash
llama-bench -m /path/to/model.gguf \
  -ngl 99 -fa 1 -mmp 0 \
  -p 512 -n 128 -d 0,8192,16384,32768 -r 3 \
  -o json > llama-bench.json
```

Add `-ctk q8_0 -ctv q8_0` if you want quantized KV cache. Any other flags are fine too: llama-bench
records them in the JSON. Just say why in `notes.md`.

### 2. Describe the machine

Create `system.toml`:

```toml
machine = "Framework Desktop"            # brand / model
apu = "Ryzen AI Max+ 395"
ram_gb = 128
gtt_gib = 110                            # optional: GTT available to the iGPU
bios_uma = "512 MB"                      # optional: dedicated VRAM set in BIOS
kernel_params = "amdgpu.gttsize=..."     # optional
os = "Fedora 43"
kernel = "6.17.1"
backend = "vulkan"                       # vulkan | rocm
backend_version = "Mesa 25.2.4"          # or "ROCm 7.0.2"
power_profile = "performance"            # optional
```

### 3. Add the folder and check it

```text
community/<your-github-user>/<YYYY-MM-DD>_<short-label>/
  llama-bench.json
  system.toml
  notes.md          # optional: what it feels like in a coding agent, anything unusual
```

```bash
python3 scripts/check_submission.py community/<you>/<folder> --fix
```

`--fix` reduces `model_filename` to the bare file name: llama-bench records the full path, which
usually contains your home directory (Linux, macOS and Windows paths). The checker also looks for IP
addresses, emails and tokens, and keeps the values shown in the README to plain text: no HTML, Markdown or URLs.
Check the files yourself before pushing anyway. The README shows the file name as the model, so keep it descriptive.

To add depths later (64K is `-d 65536`, 128K is `-d 131072`), submit a new folder. If the machine and settings are the same,
it joins your existing row in the README.

### 4. Open a pull request

The same check runs in CI, with a preview of the README table and charts. You don't need to redraw them:
that happens after the merge. Failed runs and OOMs are welcome too: put what happened in `notes.md`.

## For maintainers

Lab data flows one way, from the private lab pipeline into `data/`:

```bash
python3 publish-prep/prep.py all              # in the lab repo: rebuild and check the export
python3 scripts/import_ailab.py --dry-run     # here: checks + diff only
python3 scripts/import_ailab.py               # mirror into data/
uv run scripts/plot.py                        # redraw plots/ and the generated README sections
```

`import_ailab.py` finds the export via `--source DIR`, `$AILAB_OUT`, or `../ai-lab/publish-prep/out`.
`data/`, `plots/` and the README sections between `<!-- …:START -->` / `<!-- …:END -->` markers are
generated: change the data or the scripts, not the output. Releases follow [`CHANGELOG.md`](CHANGELOG.md#releasing).

After a merge that changes `community/`, the `Update community charts` workflow redraws `plots/` and the README
and opens a pull request (branch `automated/community-charts`). Merge it; nothing to run locally. It needs
**Settings → Actions → General → Allow GitHub Actions to create and approve pull requests**. After changing the
dependencies in `plot.py`, run `uv lock --script scripts/plot.py`.

## License

Code contributions are under the [MIT License](LICENSE); data and docs under [CC BY 4.0](LICENSE-DATA.md).
By opening a PR you agree to license your contribution that way.
