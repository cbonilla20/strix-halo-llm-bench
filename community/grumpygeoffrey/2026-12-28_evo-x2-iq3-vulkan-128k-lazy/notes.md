# EVO-X2 Vulkan: iq3, 131072 prior tokens

Extension to #7, 28 December 2026 local time. Each folder represents one invocation. Windows 11, llama.cpp b12969 (74e7f4465), flash attention, direct I/O, Q8_0 KV, default warmup, three timed repetitions per point. Power cap and thermals unknown. PP512 and TG128 measure work after the stated depth, not the time to ingest the whole context or comprehension. Only directory prefixes were removed from model filenames; measurement fields and samples are unchanged.

```text
llama-bench.exe -m Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf -ngl 99 -fa on -lm dio -ctk q8_0 -ctv q8_0 -p 512 -n 128 -d 131072 -r 3 -o json -v -lzm on
```

The initial auto run hit a physical memory guard (8125 MiB available, floor 8192 MiB). Both reported points are from the same complete retry with explicit lazy embedding reads. No partial samples were reused. The two 128K runs compare working configurations, not the effect of quantization alone.
