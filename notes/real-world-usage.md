# Real-World Usage Notes

Numbers from `llama-bench` don't capture everything. This file records how each
model/backend combination *feels* in daily use, especially with coding agents
that keep long contexts alive.

Numbers live in `data/` and `plots/`; this file is for what they do not show.
Reference the `setup_id` (see `data/setups.json`) so impressions can be tied to an exact build and flags.

## Template

### <Model> · <Quant> · <Backend> · KV <quant> (setup: `<setup_id>`)

- **Agent / client**: *(e.g., aider, OpenCode, Continue, Claude Code via a local proxy)*
- **Typical context size**: *(e.g., 20–40k tokens)*
- **Time to first token at that context**: *(seconds)*
- **Generation speed perception**: *(snappy / usable / painful)*
- **KV cache behavior**: *(prompt cache hits, re-processing after edits, OOMs)*
- **Quality notes**: *(tool-call reliability, edit accuracy)*
- **Verdict**: *(one line)*
