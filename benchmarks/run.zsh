#!/bin/zsh
set -eu
if (( $# != 3 )); then
  print -u2 "Usage: zsh benchmarks/run.zsh CHECKOUT EMPTY_RESULTS_DIR MODEL_STORAGE_DIR"
  exit 2
fi
repo_dir=${1:A}
bench_dir=${2:A}
weights_parent=${3:A}
cd "$repo_dir"
mkdir -p "$bench_dir"
if [[ -n "$(ls -A "$bench_dir")" ]]; then
  print -u2 'The results directory must be empty.'
  exit 2
fi
if [[ ! -d "$weights_parent" ]] || ! df -k "$weights_parent" | awk 'NR == 2 && $4 >= 6291456 { ok=1 } END { exit !ok }'; then
  print -u2 'The model storage directory needs at least 6 GiB free.'
  exit 2
fi
export OLLAMA_HOST=127.0.0.1:11438
if curl -fsS "$OLLAMA_HOST/api/version" >/dev/null 2>&1; then
  print -u2 'The benchmark port is already in use.'
  exit 1
fi
OLLAMA_MODELS=$(mktemp -d "$weights_parent/workbench-models.XXXXXX")
export OLLAMA_MODELS
export OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NO_CLOUD=1
export OLLAMA_GO_TEMPLATE=false
server_pid=
model=
cleanup() {
  if [[ -n "$server_pid" ]] && kill -0 "$server_pid" 2>/dev/null; then
    if [[ -n "$model" ]]; then ollama rm "$model" >/dev/null 2>&1 || true; fi
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
ollama serve >"$bench_dir/server.log" 2>&1 &
server_pid=$!
for attempt in {1..25}; do
  if curl -fsS "http://$OLLAMA_HOST/api/version"; then break; fi
  sleep 1
done
for model in qwen3:4b qwen3:8b; do
  label=${model#*:}
  memory_pressure -Q >"$bench_dir/$label.host-before.txt"
  sysctl vm.swapusage kern.memorystatus_vm_pressure_level >>"$bench_dir/$label.host-before.txt"
  df -h /System/Volumes/Data "$OLLAMA_MODELS" >>"$bench_dir/$label.host-before.txt"
  ollama pull "$model" >"$bench_dir/$label.pull.log" 2>&1
  PYTHONPATH="$repo_dir" python3 "$repo_dir/benchmarks/benchmark.py" "$bench_dir" "$model"
  ollama rm "$model"
done
