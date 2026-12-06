# Standalone llama.cpp on the Mac mini

This trial runs the same six-role Workbench jobs through standalone llama.cpp and Ollama 0.40.6, with Qwen3 4B and 8B in Q4_K_M. It extends the three-prompt runtime smoke to the full worker, with the same six briefs, two seeds, and deterministic grading as the earlier model benchmark. [Runtime smoke](open-source-tool-trials.md) · [Model benchmark](README.md)

## Measured results

Apple M6 Mac mini, 16 GiB unified memory, macOS 27.0.1. Each row represents 12 jobs. Decode rate pools completed inference calls and excludes prefill.

| Model | Server | Median job | Job range | Decode | Literal checks | Strict checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3 4B | Ollama | 6.76 s | 5.39–43.85 s | 40.72 tok/s | 11/12 | 6/12 |
| Qwen3 4B | llama.cpp | 6.70 s | 5.37–42.27 s | 43.86 tok/s | 11/12 | 6/12 |
| Qwen3 8B | Ollama | 13.15 s | 6.71–18.78 s | 24.91 tok/s | 12/12 | 7/12 |
| Qwen3 8B | llama.cpp | 12.92 s | 6.92–19.94 s | 25.95 tok/s | 12/12 | 7/12 |

The role outputs matched across servers on all 24 paired jobs. Standalone decode was 7.7% faster at 4B and 4.2% faster at 8B, while median job time fell by 0.9% and 1.7%, respectively. The slowest 4B job in both arms spent most of its time generating a 1,384-token review. These were sequential single passes. The 8B download was still active during the start of the standalone 4B run. The small differences in job time do not establish a repeatable latency advantage. Ollama remains a reasonable default for this workload.

| Model | Server | Minimum macOS free indicator | Normal pressure samples | New swap-outs |
| --- | --- | ---: | ---: | ---: |
| Qwen3 4B | Ollama | 51% | 119/119 | 0 MiB |
| Qwen3 4B | llama.cpp | 48% | 126/126 | 0 MiB |
| Qwen3 8B | Ollama | 28% | 155/155 | 0 MiB |
| Qwen3 8B | llama.cpp | 34% | 157/157 | 0 MiB |

The Mac already had roughly 8.98 GiB in swap. Each arm stayed at or below its own starting swap usage. The free indicator is a host-wide macOS metric and varies with background activity and file caching.

[Aggregate results and per-task grades](results/llama-cpp-mac-mini.json)

## Reproduce on Apple Silicon

Use Python 3.11+, Ollama 0.40.6, and the arm64 asset from [llama.cpp build 13024](https://github.com/ggml-org/llama.cpp/releases/tag/b13024). The release archive SHA-256 is `275b536fe986487c7f69520e4f1e7296069da98a462576ff74ea340c4ab42ad1`. Run from the repository root. Use a disk-backed model directory with at least 8 GiB free for both models.

In one terminal, start a scoped Ollama server. Keep the environment and model directory pointed at that instance when downloading.

```sh
export OLLAMA_MODELS="$PWD/.workbench/llama-pair-models"
export OLLAMA_HOST=127.0.0.1:11438
export OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_GO_TEMPLATE=false
ollama serve
```

In a second terminal, point at that same server and use new result directories. Set `llama_server` to the extracted executable. The blob paths are the actual model layers from the Ollama manifests. Each benchmark unloads its model before returning.

```sh
export OLLAMA_HOST=127.0.0.1:11438
model_dir="$PWD/.workbench/llama-pair-models"
results="$PWD/.workbench/llama-pair-results"
llama_server="/path/to/llama-b13024/llama-server"

ollama pull qwen3:4b
ollama pull qwen3:8b
mkdir -p "$results/ollama"

python3 -m benchmarks.llama_cpp "$results/llama-4b" qwen3:4b \
  "$model_dir/blobs/sha256-3e4cb14174460404e7a233e531675303b2fbf7749c02f91864fe311ab6344e4f" \
  "$llama_server"
python3 -m benchmarks.benchmark "$results/ollama" qwen3:4b
python3 -m benchmarks.llama_cpp "$results/llama-8b" qwen3:8b \
  "$model_dir/blobs/sha256-a3de86cd1c132c822487ededd47a324c50491393e6565cd14bafa40d0b8e686f" \
  "$llama_server"
python3 -m benchmarks.benchmark "$results/ollama" qwen3:8b

python3 -m benchmarks.summarize "$results/ollama"
python3 -m benchmarks.summarize "$results/llama-4b"
python3 -m benchmarks.summarize "$results/llama-8b"
```

Stop the scoped Ollama server with Control-C in its terminal. The standalone benchmark starts and stops its own loopback server on port 11519.

Both configurations use a 4,096-token context, a 1,536-token stage cap, temperature 0.3, one request at a time, and the same raw Qwen prompt and outer JSON schema. llama.cpp uses the model's Ollama sampling settings and can reuse the active slot's prefix. Its separate RAM prompt cache is disabled. Ollama 0.40.6 can run its own bundled llama-server, so this compares two builds and serving configurations. Cache implementation, kernels, and generated token sequences can differ despite matching the weights and request settings. [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/b13024/tools/server/README.md) · [Ollama generate API](https://docs.ollama.com/api/generate) · [Ollama runner source](https://github.com/ollama/ollama/blob/v0.40.6/llm/llama_server.go)

## Local GGUF quantization

`llama-quantize` compressed Qwen3-0.6B from a 1.509 GB BF16 GGUF to a 484 MB Q4_K_M GGUF, a 67.9% reduction. The command took 11.59 seconds wall time and reached 1.21 GB maximum resident memory. macOS reported normal pressure and unchanged swap usage in the samples immediately before and after the command.

Both the original and the quantized GGUF reloaded in fresh llama.cpp servers and returned the exact sanity answer. Each scored 0/6 on the direct strict tasks. This verifies local conversion and inference. The direct tasks provide no evidence of retained task quality because the BF16 input also failed them. The earlier Unsloth MLX export uses a different format and quantization layout. [Unsloth trial](open-source-tool-trials.md#unsloth-quantization)

## Reproduce the 0.6B GGUF quantization

Download `Qwen3-0.6B-BF16.gguf` from the [ggml-org source revision](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF/blob/afe8ad3577aa22500b3cd1c880f153b3b0e1cae8/Qwen3-0.6B-BF16.gguf). Verify SHA-256 `65a16246f5814dc0587acadcf0328186b17febf6dcaeb1b13efa9243b551d38e` and run the `llama-quantize` executable from the same arm64 archive. The input already uses GGUF, so this measures the quantization step. [llama-quantize documentation](https://github.com/ggml-org/llama.cpp/blob/b13024/tools/quantize/README.md)

```sh
/usr/bin/time -l ./llama-b13024/llama-quantize \
  Qwen3-0.6B-BF16.gguf Qwen3-0.6B-Q4_K_M.gguf Q4_K_M
```

For the sanity and strict checks, start `llama-server` with each file in turn on `127.0.0.1:11521`, using `-np 1 -ngl all -c 4096 --cache-ram 0 --no-webui`. Run the same [tokenizer setup and smoke script used for Unsloth](tool-trials/README.md) for each file.

```sh
PYTHONPATH="$PWD" python3 benchmarks/tool-trials/quantization_smoke.py gguf \
  /path/to/qwen3-0.6b-tokenizer /path/to/smoke-result.json
```
