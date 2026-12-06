# Models, inference, and host resources

This branch follows a model from its source revision through artifact production, tokenization, execution, serving, and measurement. A tool may appear at several leaves when the trial exercises a different capability. “Prior trial” links to executed Workbench evidence. “Candidate” describes a documented exercise whose result still needs a receipt. “Deferred” identifies the dependency that would change the experiment. Licenses apply to the cited software scope. Check the model card and the artifact's own terms separately.

```text
Models and inference
├── Model identity and acquisition
│   ├── Model family, instruction variant, and revision
│   ├── Registry and local artifact integrity
│   ├── Weight containers, metadata, and tokenizer
│   └── Separate embedding models
├── Artifact production
│   ├── Conversion and weight-only quantization
│   │   ├── GGUF and mixed K-quants
│   │   └── MLX and grouped affine weights
│   ├── Calibration and quality measurement
│   └── Accelerator-specific compression
├── Execution and delivery
│   ├── Native CPU/GPU runtimes
│   ├── Local servers and desktop wrappers
│   ├── Cache, scheduling, and constrained decoding
│   └── Browser, multi-host, and other accelerator targets
└── Measurement and resource controls
    ├── Synthetic prefill and decode
    ├── End-to-end role generation
    └── Pressure, swap, process RSS, and disk
```

## Model identity and acquisition

| Leaf and tool | Fit and evidence | Reproducible exercise |
| --- | --- | --- |
| Source checkpoints and cards · Qwen3 | The official 0.6B checkpoint card declares Apache-2.0. Separate size, chat template, thinking mode, and model revision in any comparison. Prior Workbench jobs used the 4B and 8B Q4_K_M weights. The 0.6B model was an export smoke fixture. [Qwen3-0.6B model card](https://huggingface.co/Qwen/Qwen3-0.6B) · [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) · [Paired evidence](../README.md) | Record repository, resolved revision, architecture, size, variant and license. Reuse one revision for all derived artifacts. |
| Registry client · `huggingface_hub` | Apache-2.0 client and CLI. Hosted registry availability and model terms vary by artifact. **Fresh probe.** [`huggingface-hub` receipt](trials.md#huggingface-hub). Further exercise. [Client](https://github.com/huggingface/huggingface_hub) · [Download documentation](https://huggingface.co/docs/huggingface_hub/guides/download) | Resolve Qwen3-0.6B revision `c1899de289a04d12100db370d81485cdf75e47ca`, fetch only `config.json`, parse `model_type`, and reopen the cached file with `local_files_only=True`. |
| Registry and content identity · Ollama | MIT. Prior pull and serve run recorded two exact GGUF layer digests from the manifests. [Ollama development](https://github.com/ollama/ollama/blob/main/docs/development.md) · [Manifest and benchmark evidence](../results/llama-cpp-mac-mini.json) | Resolve each pinned tag, SHA-256 the model layer, and compare that digest before replaying both servers. |
| GGUF metadata · `gguf` Python package | MIT through llama.cpp. Reads standardized model and tensor metadata from the artifact. **Fresh probe.** [`gguf` receipt](trials.md#gguf). Further exercise. [Reader and writer](https://github.com/ggml-org/llama.cpp/blob/master/gguf-py/README.md) | Open the retained 0.6B Q4_K_M export with `GGUFReader`, verify `general.architecture` is Qwen3, and count tensor storage types. Compare the file digest to the export receipt. |
| Tensor container · safetensors | Apache-2.0. Useful for the MLX weights and original checkpoints. **Fresh probe.** [`safetensors` receipt](trials.md#safetensors). Further exercise. [safetensors](https://github.com/safetensors/safetensors) | Save a tiny NumPy tensor, reopen with `safe_open(..., framework="numpy")`, and compare the exact names, shape, dtype, and values. Inspect keys and dtypes of the retained MLX export separately. |
| Tokenizer and chat template · Transformers and Tokenizers | Both Apache-2.0. The Qwen warm runs used serialized prompts and the Unsloth trial used the pinned source tokenizer. [Transformers chat templates](https://huggingface.co/docs/transformers/chat_templating) · [Tokenizers](https://github.com/huggingface/tokenizers) · [Prior quantization smoke](../tool-trials/quantization_smoke.py) | Render and tokenize one synthetic turn with the same revision and thinking setting. Compare token IDs and special tokens with the GGUF server tokenizer before claiming prompt parity. |
| Alternative tokenizer · SentencePiece | **Fresh probe.** [`sentencepiece` receipt](trials.md#sentencepiece). Apache-2.0. Candidate for a SentencePiece-backed model. Use a fixture built for this tokenizer. [SentencePiece](https://github.com/google/sentencepiece) | Train on a small UTF-8 fixture, then check reproducible encode/decode across a reload and inspect normalized whitespace. |
| Embeddings · Nomic Embed Text | Prior local model trial through Ollama and sqlite-vec ranked the intended note first on the fixed paraphrase. This branch supplies vectors; the retrieval trial grades the ranking. [Nomic model card](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) · [Prior evidence](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) | Run the same six synthetic notes and paraphrase. Record model revision, prefixes, vector dimensions and whether the top-ranked note matches the fixture. |

## Artifact production

| Leaf and tool | Fit and evidence | Reproducible exercise |
| --- | --- | --- |
| HF-to-GGUF conversion · llama.cpp `convert_hf_to_gguf.py` | MIT. Candidate for a local end-to-end conversion from pinned safetensors. The earlier standalone quantization started from an existing BF16 GGUF. [Conversion source](https://github.com/ggml-org/llama.cpp/blob/master/convert_hf_to_gguf.py) · [Qwen conversion guide](https://github.com/QwenLM/Qwen3/blob/main/docs/source/quantization/llama.cpp.md) | Convert the pinned 0.6B source with `--outtype bf16`, then verify architecture and tokenizer metadata before reloading. |
| GGUF weight rounding · `llama-quantize` | MIT. Prior executed BF16-to-Q4_K_M export shrank the file 67.9% and reloaded. [Quantizer](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md) · [Prior evidence and command](../llama-cpp.md#local-gguf-quantization) | Build Q4_K_M and Q8_0 from the same high-precision 0.6B GGUF, record byte sizes and elapsed time, and compare on the same held-out check set. |
| Native MLX rounding · MLX LM convert | MIT. The prior native quantization used the Unsloth MLX path. Direct `mlx_lm.convert` is a candidate for comparing converter output. [MLX LM](https://github.com/ml-explore/mlx-lm) | Convert the same source revision with `mlx_lm.convert --hf-path MODEL --mlx-path TARGET -q`, verify group size and bits from config, then run the fixed smoke prompts. |
| Native MLX export · Unsloth and Zoo | Apache-2.0 Unsloth library. Prior native group-64 affine 4-bit export and reload. The published Dynamic GGUF was a separately sourced artifact. [MLX CI inputs](https://github.com/unslothai/unsloth/blob/main/.github/workflows/mlx-ci.yml) · [Prior recipe and smoke](../tool-trials/README.md#unsloth-quantization-on-apple-silicon) | Run the pinned native recipe on the BF16 checkpoint, record the source and output sizes, and reload the generated artifact in a new process. |
| Calibration · `llama-imatrix` | **Fresh probe.** [`llama-imatrix` receipt](trials.md#llama-imatrix). MIT. Candidate to produce a calibration matrix from representative text. [Importance matrix](https://github.com/ggml-org/llama.cpp/blob/master/tools/imatrix/README.md) | Compute a matrix on a fixed synthetic corpus, export Q4_K_M with and without it from one BF16 input, and grade a distinct held-out corpus. |
| Weight quality · `llama-perplexity` | **Fresh probe.** [`llama-perplexity` receipt](trials.md#llama-perplexity). MIT. Candidate to measure language-model perplexity and distribution shift. [Perplexity](https://github.com/ggml-org/llama.cpp/blob/master/tools/perplexity/README.md) | Run BF16 and each quant on the same held-out text file with matched context. Record token count and perplexity alongside strict Workbench grades. |
| Compressor workflows · LLM Compressor | Apache-2.0. Deferred until there is a comparable environment from its support matrix and an inference runtime for the generated scheme. [LLM Compressor](https://github.com/vllm-project/llm-compressor) | Quantize the same model with a pinned calibration set under an upstream weight-only recipe, then consume the artifact in a compatible vLLM runtime. |
| Per-device quantization · torchao | Repository redistribution terms are in its license. Deferred until the precise low-bit format, device and inference kernel are selected. [torchao](https://github.com/pytorch/ao) · [License](https://github.com/pytorch/ao/blob/main/LICENSE) | Use a supported CPU or accelerator weight-only recipe, reload on that same backend, and compare memory, loss, and strict checks to the matching unquantized backend. |

The end-to-end export studies have different containers and mixed tensor layouts. Report stored bytes, precision and calibration method independently. The direct 0.6B task suite barely passed in the prior trial, so quality comparisons need a stronger baseline and held-out cases. [Export receipts](../results/unsloth-quantization.json) · [GGUF receipt](../results/llama-cpp-mac-mini.json)

## Execution and delivery

### Native runtimes and client surfaces

| Leaf and tool | Fit and evidence | Reproducible exercise |
| --- | --- | --- |
| Native GGUF runtime and HTTP · llama.cpp | MIT. Prior CPU/GPU-capable engine on Metal, benchmarked directly via `llama-server`. [Build modes](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) · [Server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) · [Prior evidence](../llama-cpp.md) | Run end-to-end Workbench grading on the pinned GGUF. Add a CPU-only `-ngl 0` run as a separate baseline to isolate acceleration. |
| Local model lifecycle · Ollama | MIT. Prior Workbench baseline. Ollama used its bundled llama-server for the GGUF comparison, so this also measures serving configuration and build differences. [Generate API](https://docs.ollama.com/api/generate) · [Pinned runner source](https://github.com/ollama/ollama/blob/v0.40.6/llm/llama_server.go) · [Prior evidence](../llama-cpp.md) | Compare Ollama and standalone latency, outputs, pressure, and swap with identical weights using the existing benchmark. |
| Native tensor runtime and CLI · MLX and MLX LM | MIT projects. Prior Apple Silicon smoke ran inference on the MLX checkpoint. [MLX](https://github.com/ml-explore/mlx) · [MLX LM](https://github.com/ml-explore/mlx-lm) · [Prior evidence](../open-source-tool-trials.md#inference-on-apple-silicon) | Load the pinned 0.6B MLX export, run the fixed verifier, and record peak allocation. Use matched artifacts to compare MLX-based servers. |
| Reference implementation · Transformers and PyTorch MPS | Transformer loader is Apache-2.0. Candidate for a BF16 reference on the GPU, with separate CPU fallback. [Transformers](https://github.com/huggingface/transformers) · [PyTorch MPS](https://docs.pytorch.org/docs/stable/notes/mps.html) | Use `AutoModelForCausalLM` and a pinned tokenizer for Qwen3-0.6B. Generate one fixed response using MPS and one using CPU, recording dtype and device. |
| Rust runtime · Candle | Apache-2.0 repository. Candidate for the runtime and packaging boundary. [Candle](https://github.com/huggingface/candle) · [Qwen3 example](https://github.com/huggingface/candle/tree/main/candle-examples/examples/quantized-qwen3) | Build upstream `quantized-qwen3` with its Metal feature and run on a supported pinned GGUF, recording the backend. The same example can supply a CPU comparison. |
| Rust HTTP runtime · mistral.rs | MIT. Documents Metal and OpenAI-compatible endpoints. **Fresh probe.** [`mistralrs` receipt](trials.md#mistralrs). Further exercise. [mistral.rs](https://github.com/EricLBuehler/mistral.rs) | Serve a supported Qwen snapshot with the documented 4-bit recipe and a single in-flight request, then replay the three prompt smoke. Record the quantization because it may differ from the baseline. |
| Desktop wrapper · Jan | The repository license states Apache-2.0 and requests attribution. Candidate for desktop setup and local HTTP. [Jan](https://github.com/janhq/jan) · [License](https://github.com/janhq/jan/blob/main/LICENSE) | Start the embedded local API, import the pinned 0.6B GGUF if supported, and run the exact identifier smoke through the endpoint. |
| Desktop harness and local model provider · Osaurus | MIT Swift project for macOS. Candidate for the model provider API on a clean local profile. [Osaurus](https://github.com/osaurus-ai/osaurus) | Load a small supported MLX artifact and run the fixed identifier prompt through the local API using only synthetic inputs. |

### Cache, scheduling, and decoding

| Leaf and tool | Fit and evidence | Reproducible exercise |
| --- | --- | --- |
| Active-slot prefix and schema · llama-server | MIT. Previously exercised native schema decoding and in-process KV reuse. The current benchmark disabled the separate RAM prompt cache. [Server completion and slots](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) · [Prior configuration](../llama-cpp.md) | Use one prompt prefix and two suffixes. Compare cached and uncached prefill with the same output checks. Add a restart only when testing explicit persistence. |
| Continuous batching and SSD prefix reuse · oMLX | Apache-2.0. Prior on-Mac test verified reused prefix tokens after restart. Continuous batching needs a separate workload. [oMLX](https://github.com/jundot/omlx) · [Prior evidence](../open-source-tool-trials.md#inference-on-apple-silicon) | Replay the fixed prefix after restarting with the same SSD cache. Then vary request concurrency independently and record queue time and per-request latency. |
| Paged scheduling · vLLM Metal | Apache-2.0 project using MLX on Apple Silicon. Candidate. This is a distinct platform plugin with its own support matrix. [vLLM Metal](https://github.com/vllm-project/vllm-metal) | Use a supported small MLX checkpoint. Compare one versus two overlapping requests on a fixed context and check outputs, p95 latency, and swap-outs. |

### Other execution targets

| Leaf and tool | Fit and evidence | Reproducible exercise |
| --- | --- | --- |
| WebGPU · WebLLM | Apache-2.0. Candidate for browser-local inference with a WebGPU-compatible browser and matching compiled model. [WebLLM](https://github.com/mlc-ai/web-llm) | Run the exact identifier smoke in a fresh browser worker, then repeat after the model loads to distinguish initialization from generation. |
| Multi-host · vLLM Metal and Ray | Deferred for a second Apple Silicon host. Upstream documents a separate distributed mode. [Multi-host instructions](https://github.com/vllm-project/vllm-metal/blob/main/docs/distributed.md) | Run the same small supported model first on one Mac, then in two-node pipeline mode. Verify identical task outputs and count transfer cost separately. |
| Server accelerators · upstream vLLM | Apache-2.0. Compare separately on a supported Linux accelerator. Track the native Mac plugin above. [vLLM](https://github.com/vllm-project/vllm) | Serve a supported model on the indicated backend and run single-user then overlapping-request measurements with the same task fixture. |
| Server accelerators and prefix scheduling · SGLang | Apache-2.0. Deferred for a documented deployment backend and reproducible 16 GiB equivalent, if available. [SGLang](https://github.com/sgl-project/sglang) | Measure cold and warm shared prefixes plus concurrent generation using the pinned model and one backend setting. |
| NVIDIA inference · TensorRT-LLM | Deferred for compatible NVIDIA hardware. Upstream license distinguishes open-source and separately licensed components. [TensorRT-LLM](https://github.com/NVIDIA/TensorRT-LLM) · [License](https://github.com/NVIDIA/TensorRT-LLM/blob/main/LICENSE) | Build or select a supported engine for the same model class, pin the engine and calibration flags, and report decode rate and output grades on that host. |

## Measurement and resource controls

| Leaf and tool | Fit and evidence | Reproducible exercise |
| --- | --- | --- |
| Prefill and decode microbenchmarks · `llama-bench` | **Fresh probe.** [`llama-bench` receipt](trials.md#llama-bench). MIT. Candidate for engine-level measurements. Prefill and decode counters measure a different path from full agent jobs. [llama-bench](https://github.com/ggml-org/llama.cpp/blob/master/tools/llama-bench/README.md) | Run `llama-bench -m MODEL.gguf -p 128 -n 32 -r 3 -o json`. Compare the same file under Metal and `-ngl 0`, preserving measured batch sizes. |
| Workbench role latency and strict grading · built-in harness | Prior full-workflow benchmarks exercise the same tasks and checkpointed roles. [Benchmark source](../benchmark.py) · [Paired server results](../llama-cpp.md) | Run identical job tasks and seeds and distinguish model load, prefill, decode, and job duration. Grade final output, not the intermediary validation text. |
| Host pressure and swap · macOS commands | Native observables, previously sampled as `memory_pressure -Q`, `vm_stat`, and `sysctl vm.swapusage`. [Apple memory pressure description](https://support.apple.com/guide/activity-monitor/view-memory-usage-actmntr1004/mac) · [Sampler](../benchmark.py) | Sample before, during and after one loaded model. Track swap-out deltas in bytes using the reported VM page size, and separate existing swap usage from new writes. |
| Process and disk counters · psutil | **Fresh probe.** [`psutil` receipt](trials.md#psutil). BSD-3-Clause. Candidate for portable RSS and disk gauges, supplemented by macOS host counters. [psutil](https://github.com/giampaolo/psutil) | Spawn a child that touches a fixed-size buffer while sampling its RSS and available disk. Compare changes during the run and after exit. Validate Metal memory with runtime metrics rather than treating RSS as an accelerator counter. |

A complete run records the artifact hash, tokenizer and chat-template revision, backend build, hardware, context length, sampling, parallelism, and cache state. Record throughput and latency per stage and across the whole job. Memory receipts need the operating-system pressure and swap deltas alongside process and runtime measurements.
