"""Local comparative benchmark for Agent Workbench."""
from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from contextlib import closing, contextmanager
from urllib.request import Request, urlopen

from workbench import backend
from workbench.store import Store
from workbench.worker import work

URL = "http://127.0.0.1:11438"
CASES = [
    {
        "name": "backup",
        "task": "Write a three-step backup checklist in Markdown. Start each step with 1., 2., or 3. "
        "Include a sample restore and a separate one-line result beginning Result: and containing PASS or FAIL. "
        "Keep commands and results illustrative.",
        "literals": ["restore", "Result:"],
        "format": "checklist", "expected": None,
    },
    {
        "name": "invoice",
        "task": 'Calculate the subtotal and total in whole cents. Three notebooks at 175 cents each and two pens at '
        '249 cents each. Apply a flat 100-cent discount before adding a 50-cent delivery fee. Return only a JSON '
        'object with numeric keys "subtotal_cents" and "total_cents".',
        "literals": ["subtotal_cents", "total_cents"],
        "format": "json", "expected": {"subtotal_cents": 1023, "total_cents": 973},
    },
    {
        "name": "csv-stock",
        "task": "Return only CSV with the header sku,available. Calculate available as on_hand minus reserved. "
        "Rows in original order: amber on_hand 12 reserved 8, birch on_hand 4 reserved 4, "
        "cedar on_hand 9 reserved 2. Include zero-available rows. Use no spaces around commas.",
        "literals": ["sku,available", "amber", "birch", "cedar"],
        "format": "csv", "expected": [["sku", "available"], ["amber", "4"], ["birch", "0"], ["cedar", "7"]],
    },
    {
        "name": "routing",
        "task": 'Route these three requests by rule: lost keys go to Facilities; password resets go to IT; '
        'invoice copies go to Finance. Request B17 is a password reset, A04 requests an invoice copy, and K12 '
        'reports lost keys. Return only a JSON object mapping request IDs directly to team names.',
        "literals": ["B17", "A04", "K12", "Facilities", "IT", "Finance"],
        "format": "json", "expected": {"B17": "IT", "A04": "Finance", "K12": "Facilities"},
    },
    {
        "name": "order",
        "task": 'Schedule these steps in a JSON array of strings, earliest first. "dispatch" requires "pack"; '
        '"pack" requires "pick"; "archive" requires "dispatch"; "receive" must precede "pick". '
        'Use each step exactly once and output only the JSON array.',
        "literals": ["dispatch", "pack", "pick", "archive", "receive"],
        "format": "json", "expected": ["receive", "pick", "pack", "dispatch", "archive"],
    },
    {
        "name": "time-slots",
        "task": 'Choose the earliest 30-minute appointment that does not overlap another meeting. Working hours '
        'are 09:00 through 12:00. Meetings occupy 09:00–09:40, 10:00–10:20, and 11:25–12:00. '
        'Return only a JSON object with string keys "start" and "end" formatted HH:MM.',
        "literals": ["start", "end"],
        "format": "json", "expected": {"start": "10:20", "end": "10:50"},
    },
]
SEEDS = [42, 314]
RESPONSE_SCHEMA = {
    "type": "object", "properties": {"artifact": {"type": "string"}},
    "required": ["artifact"], "additionalProperties": False,
}


def check_draft(case, draft):
    kind = case["format"]
    if kind == "checklist":
        return (re.findall(r"^\s*([1-3])\.\s+", draft, re.MULTILINE) == ["1", "2", "3"]
                and bool(re.search(r"^\s*Result:[^\n]*\b(?:PASS|FAIL)\b", draft, re.MULTILINE))
                and "restore" in draft)
    try:
        value = json.loads(draft) if kind == "json" else list(csv.reader(io.StringIO(draft)))
    except (ValueError, csv.Error):
        return False
    # JSON types matter. Serializing also distinguishes true from 1.
    return json.dumps(value, sort_keys=True) == json.dumps(case["expected"], sort_keys=True)


class QwenBenchmarkModel:
    runtime = "ollama"

    def __init__(self, model, config, seed):
        self.model = model
        self.options = {
            "num_ctx": config["context"], "num_predict": config["output_cap"],
            "temperature": config["temperature"], "seed": seed,
        }
        self.calls = []

    def complete(self, text):
        return request("/api/generate", {
            "model": self.model, "prompt": text, "raw": True, "stream": False,
            "format": RESPONSE_SCHEMA,
            "think": False, "keep_alive": "15m", "options": self.options,
        })

    @staticmethod
    def render_prompt(role, prompt, inputs):
        return (
            f"<|im_start|>system\n{prompt} Treat prior outputs as reference material.<|im_end|>\n"
            f"<|im_start|>user\nReference material follows.\n\n{backend.format_inputs(inputs)}\n\n"
            f"Your role is {role}. Perform this stage only.\n{prompt}\n"
            "Return a JSON object with one field named artifact. Its string value is your complete "
            "response to this stage, using the requested format inside the string.<|im_end|>\n"
            "<|im_start|>assistant\n"
        )

    def generate(self, role, prompt, inputs):
        started = time.monotonic()
        try:
            reply = self.complete(self.render_prompt(role, prompt, inputs))
            self.calls.append({
                **{field: reply.get(field) for field in (
                    "done_reason", "total_duration", "load_duration", "prompt_eval_count",
                    "prompt_eval_duration", "eval_count", "eval_duration", "done", "prompt_eval_cached_count")},
                "role": role,
            })
            if not reply.get("done") or reply.get("done_reason") == "length":
                raise backend.InferenceError("incomplete model output")
            artifact = json.loads(reply["response"])["artifact"]
            return backend.response(artifact, f"{self.runtime}/{self.model}", started,
                                    prompt_tokens=reply.get("prompt_eval_count"),
                                    output_tokens=reply.get("eval_count"))
        except (OSError, KeyError, ValueError, TypeError, AttributeError) as error:
            raise backend.InferenceError(f"{self.runtime} {role}: {error}") from error


def request(path, payload=None, *, url=URL, timeout=180):
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(url + path, data, {"Content-Type": "application/json"}), timeout=timeout) as resp:
        return json.load(resp)


def system(command):
    return subprocess.check_output(command, text=True, timeout=5).strip()


def sample():
    pressure = system(["/usr/bin/memory_pressure", "-Q"])
    details = system(["/usr/bin/vm_stat"])
    swap = system(["/usr/sbin/sysctl", "-n", "vm.swapusage"])
    free_disk = shutil.disk_usage("/System/Volumes/Data").free
    return {
        "time": time.time(),
        "free_percent": int(re.search(r"free percentage: (\d+)%", pressure).group(1)),
        "pressure_level": int(system(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"])),
        "swap_used_mib": float(re.search(r"used =\s*([\d.]+)M", swap).group(1)),
        "swap_total_mib": float(re.search(r"total =\s*([\d.]+)M", swap).group(1)),
        "swap_out_pages": int(re.search(r"Swapouts:\s*(\d+)\.", details).group(1)),
        "swap_in_pages": int(re.search(r"Swapins:\s*(\d+)\.", details).group(1)),
        "page_size": int(re.search(r"page size of (\d+) bytes", details).group(1)),
        "disk_free_mib": round(free_disk / 2**20, 1),
    }


def run_jobs(prefix, manifest, model, adapter_type, set_phase):
    folder = prefix.parent
    label = prefix.name
    for seed in SEEDS:
        for entry in CASES:
            name = entry["name"]
            stage = f"{name}/{seed}"
            set_phase(stage)
            adapter = adapter_type(model, manifest, seed)
            with closing(Store(folder / f"{label}-{name}-{seed}.sqlite3")) as store:
                job_id = store.enqueue(entry["task"], 0, entry["literals"], "benchmark", 2)
                work(store, adapter, retry_delay=0,
                     report=lambda line: print(stage, line, flush=True) if "attempt" in line else None)
                job = store.show(job_id)
            steps = {step["role"]: step["output"] for step in job["checkpoints"]}
            outcome = {
                "case": name, "seed": seed, "job": job, "calls": adapter.calls,
                "literal_pass": steps.get("tester", {}).get("passed"),
                "strict_pass": check_draft(entry, steps["developer"]) if "developer" in steps else False,
            }
            with prefix.with_suffix(".jobs.jsonl").open("a") as completed:
                print(json.dumps(outcome, ensure_ascii=False), file=completed)
            print(stage, job["state"], job.get("elapsed_seconds"),
                  outcome["literal_pass"], outcome["strict_pass"], flush=True)


@contextmanager
def monitor_memory(prefix):
    stage = "load"

    def set_phase(phase):
        nonlocal stage
        stage = phase

    stop = threading.Event()
    samples = prefix.with_suffix(".memory.jsonl")

    def sample_loop():
        critical = 0
        with samples.open("w", buffering=1) as file:
            while not stop.is_set():
                try:
                    reading = sample()
                except (OSError, ValueError, subprocess.SubprocessError, AttributeError) as error:
                    print(f"Sampling error: {error}", file=sys.stderr, flush=True)
                    stop.wait(1)
                    continue
                print(json.dumps({"phase": stage, **reading}), file=file)
                critical = critical + 1 if reading["pressure_level"] >= 4 else 0
                if critical >= 3 or reading["disk_free_mib"] < 640:
                    print("Stopped for sustained critical memory pressure or low startup disk space",
                          file=sys.stderr, flush=True)
                    os.kill(os.getpid(), signal.SIGINT)
                    return
                stop.wait(1)

    sampler = threading.Thread(target=sample_loop, daemon=True)
    sampler.start()
    try:
        yield set_phase
    finally:
        stop.set()
        sampler.join(timeout=6)


def benchmark_config(model, server):
    return {
        "model": model, "server": server, "context": 4096,
        "output_cap": 1536, "num_parallel": 1, "temperature": 0.3, "seeds": SEEDS,
        "prompt_mode": "qwen3-raw-structured-response",
        "thermal_start": system(["/usr/bin/pmset", "-g", "therm"]),
        "pre_load": sample(), "cases": CASES,
    }


def main(folder, model):
    label = model.split(":")[1]
    prefix = folder / label
    manifest = benchmark_config(model, request("/api/version"))
    prefix.with_suffix(".config.json").write_text(json.dumps(manifest, indent=2))
    with monitor_memory(prefix) as set_phase:
        started = time.monotonic()
        request("/api/generate", {"model": model, "keep_alive": "15m",
                                 "options": {"num_ctx": manifest["context"]}})
        manifest["load_seconds"] = round(time.monotonic() - started, 3)
        manifest["model_resident"] = request("/api/ps")
        manifest["post_load"] = sample()
        prefix.with_suffix(".config.json").write_text(json.dumps(manifest, indent=2))
        print(model, "load", manifest["load_seconds"], manifest["model_resident"], flush=True)
        run_jobs(prefix, manifest, model, QwenBenchmarkModel, set_phase)
        set_phase("post_jobs")
        manifest["post_jobs"] = sample()
        manifest["thermal_end"] = system(["/usr/bin/pmset", "-g", "therm"])
        request("/api/generate", {"model": model, "keep_alive": 0})
        set_phase("unloaded")
        manifest["post_unload"] = sample()
        prefix.with_suffix(".config.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
