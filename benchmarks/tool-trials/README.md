# Reproduce the tool trials

See the [trial report](../open-source-tool-trials.md) for the measured results and versions. Run the commands from the repository root on Apple Silicon. Trial databases and new receipts go under `.workbench/`.

## Evaluation and workflow trials

Use Python 3.13 and a dedicated virtual environment.

```sh
python3.13 -m venv .workbench/trial-venv
source .workbench/trial-venv/bin/activate
python -m pip install -r benchmarks/tool-trials/requirements.txt
export PYTHONPATH="$PWD"
export WORKBENCH_TRIAL_DIR="$PWD/.workbench/tool-trials"
python benchmarks/tool-trials/trial_mcp.py
python benchmarks/tool-trials/trial_otel.py
inspect eval benchmarks/tool-trials/inspect_replay.py --model mockllm/model \
  --log-dir "$WORKBENCH_TRIAL_DIR/inspect-logs" --max-connections 1
```

The bundled `replay.json` contains the 24 synthetic drafts from the paired benchmark. Inspect uses the bundled drafts and the shared strict grader. Promptfoo can replay the same file. Its nonzero result status is expected because eleven drafts fail the grader. Set `PROMPTFOO_PYTHON` to this environment's interpreter and keep `PYTHONPATH` set to the repository root. [Promptfoo offline settings](https://www.promptfoo.dev/docs/faq/#how-can-i-use-promptfoo-in-a-completely-offline-environment)

```sh
export PROMPTFOO_PYTHON="$(command -v python)"
export PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1
export PROMPTFOO_DISABLE_REMOTE_GENERATION=true PROMPTFOO_DISABLE_SHARING=1 PROMPTFOO_SELF_HOSTED=1
mkdir -p "$WORKBENCH_TRIAL_DIR"
(
  cd benchmarks/tool-trials
  npx --yes promptfoo@0.127.0 eval -c promptfooconfig.json --no-cache \
    --max-concurrency 1 --no-table -o "$WORKBENCH_TRIAL_DIR/promptfoo-results.json"
)
```

For live workflow tests, serve Ollama at `127.0.0.1:11518`, with local `qwen3:4b-instruct` and `nomic-embed-text` weights. Start a fresh trial directory for a new LangGraph restart check.

```sh
python benchmarks/tool-trials/trial_workflows.py start
python benchmarks/tool-trials/trial_workflows.py resume
python benchmarks/tool-trials/trial_workflows.py typed
python benchmarks/tool-trials/trial_memory.py
```

CrewAI uses its own environment and the same Ollama endpoint.

```sh
python3.13 -m venv .workbench/trial-crewai
.workbench/trial-crewai/bin/python -m pip install -r benchmarks/tool-trials/requirements-crewai.txt
OTEL_SDK_DISABLED=true CREWAI_DISABLE_TELEMETRY=true \
  CREWAI_STORAGE_DIR="$WORKBENCH_TRIAL_DIR/crewai-state" \
  .workbench/trial-crewai/bin/python benchmarks/tool-trials/trial_crewai.py
```

## Runtime trials

Run only one model server at a time. The harness expects Ollama on port 11518, llama.cpp on 11519, and oMLX on 11520. Use the same Qwen3 4B Instruct GGUF for Ollama and llama.cpp, 4,096 context tokens, and one in-flight request. Set `WORKBENCH_TRIAL_DIR` to a directory containing the matching MLX checkpoint at `mlx-models/Qwen3-4B-Instruct-2507-4bit`. Point oMLX at that `mlx-models` directory. The oMLX trial used one concurrent request, an explicit 5 GB memory ceiling, and a 1 GB SSD-cache cap.

```sh
python benchmarks/tool-trials/inference_trials.py ollama
python benchmarks/tool-trials/inference_trials.py llama-cpp
python benchmarks/tool-trials/inference_trials.py mlx-lm
python benchmarks/tool-trials/inference_trials.py omlx
```

After the oMLX runtime smoke, stop and restart the server with the same model and SSD-cache directory. Then run `python benchmarks/tool-trials/omlx_restart.py` in the same trial environment to check persistent prefix reuse.

## Unsloth quantization on Apple Silicon

Use a separate Python 3.13 environment for the native MLX route. The Zoo wheel supplies Mac dependencies. Install the Unsloth wheel with `--no-deps` for this pairing to avoid the default accelerator-oriented dependency set. [Unsloth MLX CI](https://github.com/unslothai/unsloth/blob/main/.github/workflows/mlx-ci.yml)

```sh
python3.13 -m venv .workbench/unsloth-venv
source .workbench/unsloth-venv/bin/activate
python -m pip install unsloth-zoo==2026.12.2
python -m pip install --no-deps unsloth==2026.12.3
export PYTHONPATH="$PWD"
trial_dir="$PWD/.workbench/unsloth-quantization"
hf download Qwen/Qwen3-0.6B --revision c1899de289a04d12100db370d81485cdf75e47ca \
  --local-dir "$trial_dir/Qwen3-0.6B"
export HF_HUB_OFFLINE=1
python benchmarks/tool-trials/quantize_unsloth.py "$trial_dir/Qwen3-0.6B" \
  "$trial_dir/Qwen3-0.6B-mlx-q4" "$trial_dir/native-quantization.json"
python benchmarks/tool-trials/quantization_smoke.py mlx "$trial_dir/Qwen3-0.6B" \
  "$trial_dir/bf16-smoke.json"
python benchmarks/tool-trials/quantization_smoke.py mlx "$trial_dir/Qwen3-0.6B" \
  "$trial_dir/mlx-q4-smoke.json" --weights "$trial_dir/Qwen3-0.6B-mlx-q4"
```

To run the published Dynamic GGUF, download it and launch a local llama.cpp server. The GGUF smoke uses the source tokenizer to render the same prompts.

```sh
HF_HUB_OFFLINE=0 hf download unsloth/Qwen3-0.6B-GGUF Qwen3-0.6B-UD-Q4_K_XL.gguf \
  --revision 50968a4468ef4233ed78cd7c3de230dd1d61a56b --local-dir "$trial_dir"
llama-server --model "$trial_dir/Qwen3-0.6B-UD-Q4_K_XL.gguf" \
  --offline --host 127.0.0.1 --port 11521 --ctx-size 4096 --parallel 1
```

Run the smoke test from another shell with the same Python environment and trial directory.

```sh
python benchmarks/tool-trials/quantization_smoke.py gguf "$trial_dir/Qwen3-0.6B" \
  "$trial_dir/dynamic-smoke.json"
```
