"""Run the existing six-role benchmark through upstream llama-server on macOS."""
import argparse
import json
from pathlib import Path
import subprocess
import time
from urllib.error import URLError

from benchmarks.benchmark import (
    RESPONSE_SCHEMA, QwenBenchmarkModel, benchmark_config, monitor_memory, request,
    run_jobs, sample, system,
)

URL = "http://127.0.0.1:11519"


class LlamaBenchmarkModel(QwenBenchmarkModel):
    runtime = "llama.cpp"

    def complete(self, text):
        reply = request("/completion", {
            "prompt": text, "stream": False, "cache_prompt": True,
            "json_schema": RESPONSE_SCHEMA, "n_predict": self.options["num_predict"],
            "temperature": self.options["temperature"], "seed": self.options["seed"],
            "top_k": 20, "top_p": 0.95, "min_p": 0.0,
            "repeat_last_n": 64, "repeat_penalty": 1.0,
            "stop": ["<|im_start|>", "<|im_end|>"],
        }, url=URL)
        timings = reply["timings"]
        return {
            "response": reply["content"], "done": reply["stop"],
            "done_reason": "length" if reply["stop_type"] == "limit" or reply["truncated"] else "stop",
            "eval_count": timings["predicted_n"], "eval_duration": round(timings["predicted_ms"] * 1e6),
            "prompt_eval_count": timings["prompt_n"],
            "prompt_eval_cached_count": timings.get("cache_n"),
            "prompt_eval_duration": round(timings["prompt_ms"] * 1e6),
        }


def wait_for_server(server):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"llama-server exited with status {server.returncode}. See the server log.")
        try:
            if request("/health", url=URL, timeout=2)["status"] == "ok":
                return
        except OSError:
            pass
        time.sleep(0.25)
    raise TimeoutError("llama-server did not become ready. See the server log.")


def main(folder, model, gguf, executable):
    folder.mkdir(parents=True, exist_ok=True)
    prefix = folder / model.split(":")[1]
    if any(folder.iterdir()):
        raise ValueError("Choose an empty results directory.")
    try:
        request("/health", url=URL, timeout=2)
    except URLError as error:
        if not isinstance(error.reason, ConnectionRefusedError):
            raise
    else:
        raise RuntimeError(f"Benchmark port already in use at {URL}.")

    version = subprocess.run([executable, "--version"], capture_output=True, text=True,
                             timeout=10, check=True)
    manifest = benchmark_config(model, {"version": (version.stdout + version.stderr).strip()})
    args = [executable, "-m", gguf, "--host", "127.0.0.1", "--port", "11519",
            "-c", str(manifest["context"]), "-np", "1", "-ngl", "all", "-fa", "auto", "-b", "512",
            "--cache-ram", "0", "--no-webui"]
    config_file = prefix.with_suffix(".config.json")
    with monitor_memory(prefix) as set_phase, prefix.with_suffix(".server.log").open("w") as log:
        started = time.monotonic()
        server = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT)
        try:
            wait_for_server(server)
            manifest["load_seconds"] = round(time.monotonic() - started, 3)
            manifest["post_load"] = sample()
            config_file.write_text(json.dumps(manifest, indent=2))
            print(model, "llama-server ready", manifest["load_seconds"], flush=True)
            run_jobs(prefix, manifest, model, LlamaBenchmarkModel, set_phase)
            set_phase("post_jobs")
            manifest["post_jobs"] = sample()
            manifest["thermal_end"] = system(["/usr/bin/pmset", "-g", "therm"])
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        set_phase("unloaded")
        manifest["post_unload"] = sample()
        config_file.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("model", choices=["qwen3:4b", "qwen3:8b"])
    parser.add_argument("gguf", type=Path)
    parser.add_argument("llama_server", type=Path)
    args = parser.parse_args()
    main(args.folder, args.model, args.gguf, args.llama_server)
