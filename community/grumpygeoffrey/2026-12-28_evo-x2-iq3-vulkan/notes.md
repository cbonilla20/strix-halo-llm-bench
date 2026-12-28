# EVO-X2: Qwen4 35B-A3B GSQ-RCO IQ3_XXS, Vulkan

28 December 2026 local time (27 December UTC). One machine, one sequential sweep. Windows reports 8000 MT/s configured; power cap and thermals unknown. llama.cpp b12969, commit 74e7f4465. Warmup enabled, three timed repetitions per point, batch 2048 / microbatch 512, 16 threads. This is a synthetic speed test, not a long-document comprehension or agent score.

```text
llama-bench.exe -m Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf -ngl 99 -fa on -lm dio -ctk q8_0 -ctv q8_0 -p 512 -n 128 -d 0,8192,16384,32768 -r 3 -o json -v
```

[Community methodology](https://github.com/cbonilla20/strix-halo-llm-bench/blob/bba0b8fd4548e2f2586da0df909d53ed55187f761c14a2f5614dfe572e01e02b/CONTRIBUTING.md). This build exposes load mode instead of the older mmap switch. Direct I/O was chosen to match the tested Windows loading policy; it is not a claim that storage performance equals other non-mmap modes. Q8_0 KV matches our Vulkan serving configuration. The log reports all 42 layers offloaded and flash attention enabled, but also a 20752.42 MiB CPU model buffer. All layers offloaded does not imply all tensors live in dedicated GPU memory.

[Source weights](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/tree/38e9fe264223145a2c0b52e77d569da0a1161e9f): the first shard and the shared ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf, locally named as the matching second shard. Both SHA-256 values matched. llama-bench model metadata is retained as emitted. Only the directory portion of model_filename was removed; JSON whitespace was normalized.

| Prior tokens | PP512 mean +/- SD (tokens/s) | TG128 mean +/- SD (tokens/s) |
|---:|---:|---:|
| 0 | 1213.00 +/- 5.03 | 56.15 +/- 0.10 |
| 8192 | 992.94 +/- 26.57 | 53.37 +/- 0.04 |
| 16384 | 818.34 +/- 6.64 | 51.63 +/- 0.02 |
| 32768 | 654.27 +/- 3.72 | 50.80 +/- 2.34 |

The slowest 32768-depth decode sample was retained. Treat small differences between 16384 and 32768 cautiously. PP512 measures the next 512 tokens after the stated depth; it is not the time to ingest the entire context.
