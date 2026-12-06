from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import sys


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def rounded(value):
    return round(value, 2)


def summarize(folder, label):
    config_file = folder / f"{label}.config.json"
    if not config_file.exists():
        return None
    config = json.loads(config_file.read_text())
    jobs = read_jsonl(folder / f"{label}.jobs.jsonl")
    samples = read_jsonl(folder / f"{label}.memory.jsonl")
    inference = [row for row in samples if "/" in row["phase"] or row["phase"] == "load"]
    if "post_jobs" in config:
        inference.append(config["post_jobs"])
    calls = [call for job in jobs for call in job["calls"]]
    complete = [call for call in calls if call.get("done_reason") == "stop" and call.get("eval_duration")]
    durations = [job["job"]["elapsed_seconds"] for job in jobs if "elapsed_seconds" in job["job"]]
    by_case = defaultdict(list)
    for job in jobs:
        by_case[job["case"]].append({
            "seed": job["seed"], "seconds": job["job"].get("elapsed_seconds"),
            "state": job["job"]["state"], "literal_pass": job["literal_pass"],
            "strict_pass": job["strict_pass"],
        })
    before = config["pre_load"]
    memory = None
    if inference:
        peak = max(sample["swap_used_mib"] for sample in [before, *inference])
        last = inference[-1]
        memory = {
            "minimum_free_pct": min(row["free_percent"] for row in inference),
            "median_free_pct": median(row["free_percent"] for row in inference),
            "before_free_pct": before["free_percent"],
            "before_swap_used_mib": before["swap_used_mib"],
            "peak_swap_used_mib": peak,
            "after_swap_used_mib": last["swap_used_mib"],
            "swap_out_mib": rounded((last["swap_out_pages"] - before["swap_out_pages"])
                                    * before["page_size"] / 2**20),
            "swap_in_mib": rounded((last["swap_in_pages"] - before["swap_in_pages"])
                                   * before["page_size"] / 2**20),
            "pressure_samples": dict(Counter(row["pressure_level"] for row in inference)),
            "minimum_startup_disk_free_mib": min(row["disk_free_mib"] for row in inference),
        }
    return {
        "jobs": len(jobs), "planned": len(config["cases"]) * len(config["seeds"]),
        "literal_pass": sum(job["literal_pass"] is True for job in jobs),
        "strict_pass": sum(job["strict_pass"] is True for job in jobs),
        "states": dict(Counter(job["job"]["state"] for job in jobs)),
        "load_seconds": config.get("load_seconds"),
        "quantization": config.get("model_resident", {}).get("models", [{}])[0].get("details"),
        "resident_bytes": config.get("model_resident", {}).get("models", [{}])[0].get("size"),
        "gpu_bytes": config.get("model_resident", {}).get("models", [{}])[0].get("size_vram"),
        "median_job_seconds": rounded(median(durations)) if durations else None,
        "job_seconds_range": [min(durations), max(durations)] if durations else None,
        "total_job_seconds": rounded(sum(durations)),
        "evaluated_output_tokens": sum(call.get("eval_count") or 0 for call in calls),
        "pooled_eval_tokens_per_second": (
            rounded(10**9 * sum(call["eval_count"] for call in complete)
                    / sum(call["eval_duration"] for call in complete)) if complete else None
        ),
        "call_reasons": dict(Counter(call["done_reason"] for call in calls)),
        "memory": memory, "by_case": by_case,
        "server_version": config["server"]["version"],
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    results = {label: summarize(folder, label) for label in ("4b", "8b")}
    print(json.dumps(results, indent=2))
