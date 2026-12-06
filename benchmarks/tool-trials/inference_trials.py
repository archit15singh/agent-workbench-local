"""Small sequential interoperability and decode smoke for local runtimes."""
import json
import statistics
import subprocess
import sys
import time

from trial_common import MODEL, OLLAMA_URL, TRIAL_DIR, request

WORKLOAD = [
    ("routing", 'Reply with exactly the text ROUTE-204 and no punctuation.'),
    ("json", 'Output only a JSON object with the keys ticket and severity. The ticket equals ACK-204 and severity is numeric 2.'),
    ("prose", 'In about 60 words, explain why a sample restore is useful after backing up files. Include the word restore.'),
]

def correct(name, text):
    if name == "routing":
        return text.strip() == "ROUTE-204"
    if name == "json":
        try:
            return json.loads(text) == {"ticket": "ACK-204", "severity": 2}
        except ValueError:
            return False
    return "restore" in text.lower() and len(text.split()) >= 25

def prompt_for(text):
    return f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n"

def run_http(label, text):
    if label == "ollama":
        body = request(OLLAMA_URL, "/api/generate", {
            "model": MODEL, "prompt": prompt_for(text), "raw": True, "stream": False,
            "options": {"num_ctx": 4096, "num_predict": 128, "temperature": 0},
        })
        return body["response"], body["eval_count"], 1e9 * body["eval_count"] / body["eval_duration"], None
    if label == "llama-cpp":
        body = request("http://127.0.0.1:11519", "/completion", {
            "prompt": prompt_for(text), "n_predict": 128, "temperature": 0,
            "stop": ["<|im_end|>", "<|im_start|>"], "cache_prompt": False,
        })
        times = body["timings"]
        return body["content"], times["predicted_n"], times["predicted_per_second"], None
    service = "http://127.0.0.1:11520"
    model = request(service, "/v1/models")["data"][0]["id"]
    body = request(service, "/v1/chat/completions", {
        "model": model, "messages": [{"role": "user", "content": text}], "max_tokens": 128, "temperature": 0,
    })
    return body["choices"][0]["message"]["content"], body["usage"]["completion_tokens"], None, None

def mlx_runner(path):
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler
    model, tokenizer = load(str(path))
    sampler = make_sampler(temp=0.0)
    def generate(text):
        chunks = list(stream_generate(model, tokenizer, prompt=prompt_for(text), max_tokens=128,
                                      sampler=sampler))
        last = chunks[-1]
        return "".join(chunk.text for chunk in chunks), last.generation_tokens, last.generation_tps, last.peak_memory
    return generate

def host_sample():
    pressure = subprocess.check_output(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"], text=True).strip()
    swap = subprocess.check_output(["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True).strip()
    return {"pressure_level": int(pressure), "swap_usage": swap}

if __name__ == "__main__":
    label = sys.argv[1]
    folder = TRIAL_DIR
    folder.mkdir(parents=True, exist_ok=True)
    before = host_sample()
    run = mlx_runner(folder / "mlx-models/Qwen3-4B-Instruct-2507-4bit") if label == "mlx-lm" else lambda t: run_http(label, t)
    run("Reply only with the word READY.")
    outcome = []
    for name, brief in WORKLOAD:
        started = time.monotonic()
        answer, tokens, tps, peak = run(brief)
        outcome.append({"case": name, "answer": answer, "passed": correct(name, answer),
                        "seconds": round(time.monotonic() - started, 3),
                        "tokens": tokens, "decode_tps": round(tps, 2) if tps else None,
                        "runtime_peak_memory_gb": round(peak, 3) if peak else None,
                        "host_after_case": host_sample()})
    (folder / f"inference-{label}.json").write_text(json.dumps({"before": before, "jobs": outcome}, indent=2))
    print(label, sum(item["passed"] for item in outcome), "/", len(outcome),
          "median wall", round(statistics.median(item["seconds"] for item in outcome), 3),
          "decode", [item["decode_tps"] for item in outcome], flush=True)
    if label == "omlx":
        prefix = "\n".join(f"Reference entry {n}: The inventory note identifies one historical warehouse shipment."
                           for n in range(96))
        cache_trials = []
        for item in ("REF-521", "REF-522"):
            started = time.monotonic()
            reply = request("http://127.0.0.1:11520", "/v1/chat/completions", {
                "model": request("http://127.0.0.1:11520", "/v1/models")["data"][0]["id"],
                "messages": [{"role": "system", "content": prefix},
                             {"role": "user", "content": f"Output exactly {item}."}],
                "temperature": 0, "max_tokens": 32,
            })
            cache_trials.append({"seconds": round(time.monotonic() - started, 3),
                                 "usage": reply["usage"], "pass": reply["choices"][0]["message"]["content"].strip() == item})
        (folder / "omlx-prefix.json").write_text(json.dumps(cache_trials, indent=2))
        print("oMLX same prefix on two requests:", cache_trials)
