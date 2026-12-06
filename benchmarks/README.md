# Qwen3 4B and 8B on a 16 GB Mac mini

The benchmark runs the same six Workbench jobs twice per model, with fixed seeds 42 and 314. The tasks cover a backup checklist, invoice arithmetic, CSV stock reconciliation, ticket routing, dependency ordering, and appointment scheduling. Each job uses a fresh database and a memory scope so it runs all six stages without carrying observations forward to another job.

Both models use the original Qwen3 Q4_K_M variants, one Ollama request at a time, a 4,096-token context, a 1,536-token output cap, and temperature 0.3. The harness sends the same Workbench role instructions through Ollama's raw generation endpoint. A JSON schema constrains both models to one response field. Workbench checks the text inside that field. The repository's everyday default stays Qwen3 4B Instruct. [Ollama generation API](https://docs.ollama.com/api/generate)

## Measured results

| Metric | Qwen3 4B | Qwen3 8B |
| --- | ---: | ---: |
| Median job time | 7.54 s | 13.40 s |
| Job time range | 6.68–52.91 s | 6.47–21.23 s |
| Ollama decode throughput | 34.86 tokens/s | 23.60 tokens/s |
| Ollama load time, weights already downloaded | 1.61 s | 1.34 s |
| Ollama resident size, fully on GPU | 3.18 GB | 5.08 GB |
| macOS memory pressure | Normal in all 136 samples | Normal in all 161 samples |
| macOS free-percentage indicator, pre-load to minimum | 77% to 47% | 73% to 32% |
| Swap used, pre-load to peak | 9,413.94 to 9,413.94 MiB | 9,405.94 to 9,405.94 MiB |
| Swap-outs during load and inference | 0 MiB | 0 MiB |
| Workbench literal checks passed | 11/12 | 12/12 |
| Strict format and answer checks passed | 6/12 | 7/12 |

The 4B median was 44% lower. Its slowest job spent 39.3 seconds in the reviewer stage. The 8B model passed both routing checks and one of the two checklist checks. The 4B model passed both checklist checks. Both models missed both invoice and both scheduling checks. The suite has six briefs and two seeds per brief, so the pass rates describe this workload. The load timings include the OS file-cache state at each load.

[Aggregate results and per-task scores](results/mac-mini-m6-2026-12-06.json)

The [standalone llama.cpp trial](llama-cpp.md) repeats this workload across two serving configurations and tests local GGUF quantization.

## Run on macOS

Install Python 3.11+ and Ollama. Run from the checkout and provide an existing disk-backed directory with at least 6 GiB free for the one model stored at a time. The benchmark was run with Ollama 0.40.6 on a 16 GB Apple M6 Mac mini running macOS 27.0.1. The runner uses a local Ollama server on port 11438 and removes the temporary model weights after each run.

```sh
zsh benchmarks/run.zsh . .workbench/paired-benchmark /path/to/model-storage
python3 benchmarks/summarize.py .workbench/paired-benchmark
```

The runner writes results, Ollama timings, and one-second macOS samples under the supplied result directory. Standalone model load time excludes downloading the weights. Workbench job latency is measured after model load and includes inference retries. Decode speed uses Ollama's evaluation counts and durations for completed responses.

Workbench's tester checks that an artifact is nonempty and contains the requested literals. The stricter benchmark checks the checklist structure or compares the CSV and parsed JSON with reference answers. Either check can pass when the model's independent review is incomplete. Jobs that never reached the tester have no measured Workbench pass rate.

The sampler records macOS memory pressure, the `memory_pressure -Q` free-percentage indicator, and cumulative swap activity from `vm_stat`. Peak swap used comes from `vm.swapusage`. Swap can already be in use at the start, so compare changes against each model's baseline. The run stops for sustained critical pressure or low startup-disk space.

An initial RAM-disk attempt at 8B reached critical pressure during loading. Swap used rose from 7.73 to 9.78 GiB. The disk-backed run avoids holding a separate RAM-disk copy of the weights.
