# Community benchmarks

Benchmarks from other Strix Halo machines (64 / 96 / 128 GB, any kernel, ROCm or Vulkan build).
They are kept apart from the lab data in [`../data/`](../data/) because they come from different
machines, tools and setups. See [`CONTRIBUTING.md`](../CONTRIBUTING.md) for how to submit one.

```text
community/
  <github-user>/
    <YYYY-MM-DD>_<label>/
      llama-bench.json   # raw `llama-bench -o json` output
      system.toml        # machine description
      notes.md           # optional
```

By submitting, contributors license their data under CC BY 4.0, like the rest of the data in this repository.
