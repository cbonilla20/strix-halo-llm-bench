# Data

Imported unchanged from the lab's publishing pipeline by [`scripts/import_ailab.py`](../scripts/import_ailab.py).
Do not edit by hand; the next import overwrites it. Licensed under [CC BY 4.0](../LICENSE-DATA.md).

| File | Content |
| :--- | :--- |
| `runs/<run_id>.json` | one record per run, schema `ailab.run/v1` (below) |
| `runs.csv` | one row per run: setup columns + a headline metric |
| `metrics.csv` | long format: one row per metric value, with its dimensions |
| `setups.json` | setups the runs point at: model file and quant, llama.cpp build, backend, server flags, evidence |
| `hardware.json` | machines and their dated host state (GTT limit, kernel command line, kernel, firmware) |
| `import.json` | when the data was imported, counts per suite/status, sha256 of the files above |

## Run record (`ailab.run/v1`)

```jsonc
{
  "schema": "ailab.run/v1",
  "run_id": "20261216_speed_qwen4-1216-m6-mtp3",   // <date>_<suite>_<label>, unique
  "label": "qwen4-1216-m6-mtp3",
  "suite": "speed",                // llama-bench | speed | depth | quality | bench-suite | perplexity | op-tests
  "date": "2026-12-16T18:54:16",
  "date_source": "mtime",          // manifest | embedded | mtime: where the date came from
  "status": "ok",                  // ok | superseded | partial | unmapped
  "setup_id": "qwen4-35b-a3b/m6-mtp3",                 // -> setups.json
  "hardware_id": "evo-x2", "hardware_epoch": {"from": "2026-10-09", "gtt_gib": 84},
  "confidence": "high",            // how sure the setup mapping is: high | medium | low | none
  "params": {"harness": "bench_speed.py"},             // run-level / client-side parameters
  "metrics": [ {"name": "decode_tps_median", "value": 58.78, "unit": "tok/s"},
               {"name": "prefill_tps", "value": 1002.6, "unit": "tok/s", "depth": 10921} ],
  "observed_config": null,         // what the run itself recorded (llama-bench rows, server stamp)
  "items": [],                     // per-item detail: prompts, answers, per-repetition numbers
  "notes": "",                     // why this run exists, why it was superseded, what went wrong
  "source": {"path": "results/...", "format": "speed", "sha256": "...", "rule": "..."}
}
```

Metric dimensions: `n` (denominator for counts and scores), `depth` (context tokens), `prompt`
(prompt class), `variant` (sub-category, e.g. quality category or ubatch/KV combination), `test`
(llama-bench `pp512` / `tg128`), `stddev`, `samples`, `suite_version` (quality suite 1 or 2), `budget_tokens`
and `within_min` (quality budget curves, below).

## Metrics

| Metric | Unit | Meaning |
| :--- | :--- | :--- |
| `decode_tps`, `decode_tps_median/mean/min/max` | tok/s | generation speed; for server suites measured end-to-end by the client, so speculative decoding is included |
| `prefill_tps` | tok/s | prompt processing speed at `depth` tokens |
| `ttft` | s | time to first token at `depth` |
| `draft_accept_rate` | 0–1 | accepted / drafted tokens (MTP and draft models) |
| `draft_tokens` | count | total drafted tokens over the speed runs |
| `sanity_checks_passed` | of `n` | trivial correctness checks run beside the speed test |
| `score` | of `n` | items passed; no `variant` = total, with `variant` = per category |
| `score_reported` | of `n` | the total the harness printed, kept only when it disagrees with the item count |
| `truncated_items` | of `n` | quality items that hit the token limit |
| `score` with `variant: at_tokens` | of `n` | suite v2: items that passed within `budget_tokens` generated tokens (thinking included; tool items count all turns) |
| `score` with `variant: within_min` | of `n` | suite v2: items that passed within `within_min` minutes on this machine (depends on its decode speed) |
| `gen_tokens_total`, `gen_tokens_median_pass` | tokens | suite v2: tokens generated over the suite, and the median per passed item |
| `tokens_per_point` | tokens | suite v2: `gen_tokens_total` ÷ items passed |
| `truncated_in_thinking_n` | of `n` | suite v2: items cut off before the model left its thinking block |
| `wall_time` | min | duration of the suite |
| `responses_with_leak`, `foreign_chars` | of `n`, count | foreign-script leakage in multilingual answers |
| `power_mean` | W | mean amdgpu hwmon power (SMU-reported, not wall power) |
| `tok_per_joule` | tok/J | tokens/s ÷ `power_mean` |
| `perplexity` | – | final PPL estimate (`stddev` = ±) |
| `tests_passed`, `backends_passed` | of `n` | `test-backend-ops` results |
| `decode_tps_sustained_first/last`, `sustained_duration`, `temp_max` | tok/s, s, °C | thermal soak in the behaviour suite |

## Known limits

- Older runs did not record their setup; it was reconstructed from configs, logs and notes. Trust it as far as `confidence` says.
- `date_source = mtime` assumes the file was written when the run ended.
- Paths in `source` and `setups.json` evidence refer to the private lab repo and are kept for traceability only.
