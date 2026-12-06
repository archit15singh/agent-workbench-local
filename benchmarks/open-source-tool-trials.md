# Open-source tools for Agent Workbench Local

Tested on 2026-12-06 on the same 16 GiB Apple M6 Mac mini as the [paired Qwen3 benchmark](README.md). The shortlist favors open-source tools that can run locally and address a distinct part of Workbench. The trials used an isolated workspace and localhost model endpoints. No Workbench runtime code or dependencies changed.

**Recommendation.** Keep the current Ollama and SQLite worker. Use the strict benchmark checks for acceptance and add FTS5 when saved notes need keyword retrieval. Inspect is the best fit when the Python benchmark needs portable evaluation logs. Trial oMLX for workloads with long, repeated prefixes. Add LangGraph if the worker needs branching or resumable review steps.

## Inference on Apple Silicon

Three short prompts tested an exact identifier, a JSON extraction, and a prose answer. Models were already loaded, temperature was zero, and each runtime was run by itself. The table shows the median of three wall times and the decode rate for the longest answer in the suite. Each number is a smoke test on this Mac, with no estimate of run-to-run variance.

| Tool tested | Checks | Median wall time | Longest-answer decode |
| --- | ---: | ---: | ---: |
| Ollama 0.40.6 | 3/3 | 0.402 s | 49.0 tokens/s |
| Standalone llama.cpp, build 11669 | 3/3 | 0.427 s | 48.3 tokens/s |
| MLX LM 0.32.2 on MLX 0.32.5 | 3/3 | 0.666 s | 49.3 tokens/s |
| oMLX 0.8.5 | 3/3 | 0.452 s | See shared-prefix trial |

Ollama and the standalone llama.cpp process used the same Qwen3 4B Instruct Q4_K_M GGUF and the same bundled build of llama.cpp. This isolates the serving path. MLX LM and oMLX used the same community Qwen3 4B Instruct MLX 4-bit pack at revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`. The MLX pack uses a different quantization and oMLX applied its chat template, so comparisons across those groups are between tested configurations. MLX LM reported up to 2.41 GB of runtime peak memory. The macOS readings before the suite and after each prompt were normal throughout the successful runs, and swap used was unchanged within each suite. Those readings do not establish peak system memory use. [Ollama](https://github.com/ollama/ollama), [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [MLX LM](https://github.com/ml-explore/mlx-lm), [MLX weights](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit), [oMLX](https://github.com/jundot/omlx)

oMLX's automatic safe tier initially refused the model with HTTP 507. Its estimated model size was 2.21 GB and the dynamic ceiling was 2.17 GB. A local 5 GB ceiling, one concurrent request, and a 1 GB SSD-cache cap let the same model run. In a two-request test, the server reported 1,280 cached tokens out of a 1,451-token prompt on the second request. Both returned the requested identifier. Wall time dropped from 1.588 s to 0.407 s and time to first token from 1.47 s to 0.29 s. After a server restart, the first request again reported 1,280 cached tokens and returned the correct identifier. Its wall time was 1.716 s, including a reported 1.28 s model load. This verifies SSD cache reuse for one controlled prefix. [oMLX configuration](https://github.com/jundot/omlx#cli-configuration)

## Workflow, recall, evaluation, and tools

| Tool tested | Result on the Mac | Fit for Workbench |
| --- | --- | --- |
| LangGraph 1.2.25 + SQLite checkpointer 3.1.3 | A subprocess run paused after the local model drafted `ACK-204`. A second OS process opened the same SQLite checkpoint, verified the draft, and left the draft invocation count at one. [Persistence](https://docs.langchain.com/oss/python/langgraph/checkpointers) | Take it up when workflows need branching, interruption, or resumption across processes. |
| PydanticAI 2.79.0 | `NativeOutput` through Ollama returned a validated ticket, integer severity, and owner with the expected values in one extraction. [Ollama integration](https://pydantic.dev/docs/ai/models/ollama/) | Wrap stages whose output must conform to a schema. Keep deterministic checks for arithmetic and other domain values. |
| CrewAI 1.15.50 | A sequential two-agent crew extracted `ACK-204` and returned `VERIFIED: ACK-204`. The provider estimated token counts and assumed an 8,192-token context for this model unless configured explicitly. [Local LLM connections](https://docs.crewai.com/en/learn/llm-connections) | Useful for authoring role-based demos. The two-role test showed no advantage over the existing fixed-stage worker. |
| SQLite FTS5 | Found the intended note for “corrupted backup” in a six-note synthetic corpus and returned no hit for “recover a damaged archive safely.” [FTS5](https://sqlite.org/fts5.html) | Add first for exact names, identifiers, and phrases without an embedding model. |
| sqlite-vec 0.1.9 + local Nomic embeddings | A 768-dimensional cosine search ranked the intended note first for the same paraphrase. This was one labeled paraphrase, and the embedding model is an additional runtime dependency. [Extension](https://github.com/asg017/sqlite-vec), [embedding model](https://ollama.com/library/nomic-embed-text) | Add if real query logs show enough paraphrase misses to warrant vector indexing. |
| Inspect AI 0.3.295 | Replayed 24 saved drafts in a Python task with the same strict checker and a mock model. All 24 grader decisions matched the original run, with 13 passes. [Scorers](https://inspect.aisi.org.uk/scorers.html) | Integrates naturally with the existing Python grader and produces evaluation logs. |
| Promptfoo 0.127.0 | Replayed the same drafts through a local provider and Python assertions. Matched all 24 decisions, with 13 passes, 11 failures, and zero evaluation errors. Recorded zero model tokens. [Assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/) | Useful when the team prefers declarative test configurations and side-by-side reports. |
| MCP Python SDK 2.3.0 | A stdio client discovered a local stock-calculation tool and returned structured `{"result":4}`. The SDK uses `MCPServer` in v2. [Python SDK v2 migration](https://py.sdk.modelcontextprotocol.io/v2/migration/) | A small stdio tool surface is suitable for deterministic capabilities. This trial called the tool directly, so model-driven tool selection remains to be measured. |
| OpenTelemetry Python SDK 1.46.1 | An in-memory exporter captured one job span and two correctly linked role spans with model and check attributes. [Python instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/) | Use when stage timing and provenance need to flow to a local trace viewer. No collector was needed for the test. |

The evaluation tools agreed because they ran the same deterministic grader on the same saved drafts. This verifies integration and replay. [Trial scripts and reproducibility instructions](tool-trials/README.md) · [Machine-readable results](results/open-source-tool-trials.json)

## Unsloth quantization

On the same Mac, Unsloth 2026.12.3 with Unsloth Zoo 2026.12.2 loaded the official unquantized Qwen3-0.6B BF16 checkpoint from disk and saved an affine 4-bit MLX checkpoint with group size 64. Weight files shrank **62.8%**, from **1,503 MB to 559 MB**. The load took 4.30 s and the quantized save took 0.66 s. MLX reported 1.44 GB of peak runtime allocation, and macOS reported normal pressure before and after the export. The output contains packed weights alongside BF16 tensors. [Unsloth's Apple Silicon setup](https://github.com/unslothai/unsloth/blob/main/.github/workflows/mlx-ci.yml) · [Qwen3-0.6B source checkpoint](https://huggingface.co/Qwen/Qwen3-0.6B)

| Artifact | Runtime | Weight file size | Basic generation | Strict direct prompts |
| --- | --- | ---: | ---: | ---: |
| Official Qwen BF16 | MLX LM | 1,503 MB | Pass | 0/6 |
| Locally quantized Unsloth affine 4-bit | MLX LM | 559 MB | Pass | 1/6 |
| Unsloth's published Dynamic UD-Q4_K_XL | llama.cpp | 405 MB | Pass | 0/6 |

I reloaded the locally exported checkpoint in a fresh MLX LM process. I downloaded the Dynamic GGUF from Unsloth and loaded it separately in llama.cpp. All three artifacts returned the exact word requested in the basic generation check. The six strict checks use the same briefs as the earlier benchmark with one direct generation per brief. The earlier 4B and 8B benchmark used a structured response envelope and full Workbench jobs. This small trial establishes export and inference compatibility, with too few useful answers to rank quality. [Published Dynamic GGUF](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF) · [Unsloth Dynamic quantization method](https://www.unsloth.ai/blog/dynamic-v2) · [Quantization receipt](results/unsloth-quantization.json)
