# Agent Workbench Local tool taxonomy

Workbench runs six roles over a shared local model. The taxonomy follows the choices from model acquisition through execution and verification. Each branch breaks into narrower capabilities. Candidate rows link upstream documentation and specify the input, observable result, or hardware needed for a useful test.

```text
Agent Workbench Local
├── Models, inference, and host resources
│   ├── Acquire → source revision → registry → metadata → tokenizer
│   ├── Produce → convert → calibrate → quantize → validate artifact
│   ├── Execute → native engine → server → scheduler and KV cache
│   └── Measure → microbenchmark → full jobs → pressure, swap, disk
├── Execution, durable state, and tools
│   ├── Control flow → fixed sequence → graph/events → tools and handoffs
│   ├── Model adapters → transport → schema/types → constrained output
│   ├── Durable state → embedded queue → broker → replay and recovery
│   └── Tool boundary → typed function → process → MCP → A2A
└── Retrieval, quality, and operations
    ├── Memory → chunking → lexical and fuzzy → embeddings and vectors
    ├── Evaluation → exact grading → schemas and properties → retrieval metrics
    ├── Observability → spans → OTLP → storage and trace readback
    └── Reproducibility → versions → environment → artifact → distribution
```

| Research branch | What the experiments checked |
| --- | --- |
| [Models, inference, and host resources](inference.md) | Pinned source revision, tensor and tokenizer round trips, GGUF metadata, native mistral.rs inference, llama.cpp microbenchmark and quantization utilities, process memory |
| [Execution, model adapters, durable state, and tools](workflow.md) | Local and fixture model clients, typed output, workflow decisions, retry and replay behavior, SQLite durability, broker fixtures, and an MCP tool call |
| [Retrieval, evaluation, telemetry, and reproducibility](quality.md) | Lexical and vector queries, 24 saved Workbench grades, no-model metrics, two-span trace readback, environment reproduction, and installable build artifacts |

## What was measured

The new probes use a 16 GiB Apple M6 Mac mini with macOS 27.0.1 and Python 3.13.18. They run in isolated processes with synthetic inputs. Four HTTP adapters and mistral.rs generated answers from the retained Qwen3-0.6B Q4_K_M model. Most other probes checked package behavior with deterministic data. RQ used an emulated broker, Celery ran in eager mode, and vector stores used supplied vectors. Their outcomes describe those configurations. [Probe outcomes](trials.md) · [Machine-readable receipt](../results/recursive-tool-trials.json)

The earlier full-job comparison is the appropriate source for choosing between Ollama and llama.cpp. Likewise, model-size and quantization results retain their own baselines and workload definitions. [Prior tool trials](../open-source-tool-trials.md) · [Matched servers and GGUF export](../llama-cpp.md) · [4B versus 8B](../README.md)

## Research boundaries

The catalog covers representative open-source projects with a concrete Workbench use, plus a few clearly labeled source-available or platform-specific candidates. It records the projects found in this dated sweep. A **fresh probe** links a delivered run. A **prior trial** links an earlier published run. A **candidate** has a documented trial that still needs execution. A **deferred** entry names a missing backend, device, host, or comparable test condition. The **further exercise** on a fresh-probe row describes a broader trial than the receipt.

Desktop wrappers, additional service deployments, alternate accelerator paths, and multi-host scheduling remain candidates or deferred entries. Native test runs covered only the Apple Silicon environment described above. The organized inventory and receipts separate code that executed from products evaluated through documentation.

## Repeat the probes

Use Python 3.13 with separate environments. The requirements pin the direct dependencies tested here. Native binaries and a compatible GGUF are also needed for native and HTTP probes. The quantization report records how to reproduce the tested Qwen3-0.6B file. [Q4_K_M export recipe](../llama-cpp.md#reproduce-the-06b-gguf-quantization)

```sh
python3.13 -m venv .workbench/taxonomy-core
python3.13 -m venv .workbench/taxonomy-workflow
core="$PWD/.workbench/taxonomy-core"
workflow="$PWD/.workbench/taxonomy-workflow"
"$core/bin/pip" install uv==0.13.13
"$core/bin/uv" pip install --python "$core/bin/python" -r benchmarks/taxonomy/requirements-core.txt
"$core/bin/uv" pip install --python "$workflow/bin/python" -r benchmarks/taxonomy/requirements-workflow.txt
export WORKBENCH_UV="$core/bin/uv"
export WORKBENCH_GGUF="/path/to/Qwen3-0.6B-Q4_K_M.gguf"
export WORKBENCH_LLAMA_BENCH="/path/to/llama-b13024/llama-bench"
export WORKBENCH_MISTRALRS="/path/to/mistralrs"
export WORKBENCH_JAEGER="/path/to/jaeger"

"$core/bin/python" benchmarks/taxonomy/run.py .workbench/taxonomy-core.json --group core
"$workflow/bin/python" benchmarks/taxonomy/run.py .workbench/taxonomy-workflow.json --group workflow-quality
```

For the four HTTP probes, start the b13024 llama-server in a separate terminal with the same GGUF path.

```sh
/path/to/llama-b13024/llama-server -m "$WORKBENCH_GGUF" \
  --host 127.0.0.1 --port 11524 --alias workbench-qwen -np 1 -c 4096 --cache-ram 0 --no-webui
```

When its health endpoint reports ready, run the probes from the checkout.

```sh
"$core/bin/python" benchmarks/taxonomy/run.py .workbench/taxonomy-http.json --group local-http
```

Pass specific IDs such as `pytest jsonschema` after the output path to run a subset. The runner writes each result as it finishes and keeps diagnostic logs beside its receipt. Set the environment variables only for the probes that use them. Network is used for the package setup, anonymous Hub metadata, the signed DuckDB VSS extension, the Temporal test server, Python build tools, and the first uv sync. Tools that serve HTTP use loopback.

The binaries were the Apple Silicon assets for llama.cpp b13024, mistral.rs v0.9.5, and Jaeger v2.23.0. The archive hashes are in the receipt. [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13024) · [mistral.rs release](https://github.com/EricLBuehler/mistral.rs/releases/tag/v0.9.5) · [Jaeger release](https://github.com/jaegertracing/jaeger/releases/tag/v2.23.0)
