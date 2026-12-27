# EVO-X2: Qwen4 35B-A3B Abliterated UD-Q4_K_XL, Vulkan

28 December 2026 Brussels time (27 December UTC). One machine and one sweep, three timed repetitions at each point, warmup enabled. Windows 11 build 26300, AMD 32.0.31007.1017, Balanced. Windows reports 8000 MT/s configured; thermals and power limit unknown.

[Weights](https://huggingface.co/mrfakename/Qwen4-35B-A3B-abliterated-GGUF/tree/7a50b8a1760eae9aa93269d309c1f199e142656a/UD-Q4_K_XL). Both local SHA-256 digests matched the two upstream shards. The local filenames include Abliterated; llama-bench describes the type as Q4_K - Medium. Original metadata retained apart from removing model directory prefixes. JSON whitespace normalized.

```text
llama-bench.exe -m Qwen4-35B-A3B-Abliterated-UD-Q4_K_XL-00001-of-00002.gguf -ngl 99 -fa on -lm dio -ctk q8_0 -ctv q8_0 -p 512 -n 128 -d 0,8192,16384,32768 -r 3 -o json -v
```

llama.cpp b12969 (74e7f4465). This build uses load mode instead of the old mmap flag. Direct I/O and Q8_0 KV match the companion IQ3 test. Flash Attention enabled, 42/42 layers offloaded; a separate CPU model buffer remained. Batch 2048 / microbatch 512, 16 threads. One depth means tokens already in context before the measured PP512 or TG128 block. Synthetic speed, not answer quality.
