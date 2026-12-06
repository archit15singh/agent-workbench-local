"""Run the taxonomy's executable probes and write a machine-readable receipt."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from probes import GROUPS, PROBES, ROOT

DISTRIBUTIONS = {"otlp-http": "opentelemetry-exporter-otlp-proto-http", "duckdb-vss": "duckdb"}
SYSTEM_TOOLS = {"llama-bench", "sqlite-queue", "sqlite-wal", "uv", "mistralrs", "jaeger", "llama-imatrix", "llama-perplexity"}


def run(tool, log_dir):
    started = time.monotonic()
    environment = {
        **os.environ, "PYTHONPATH": str(ROOT), "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1", "ANONYMIZED_TELEMETRY": "False",
        "OTEL_SDK_DISABLED": "false", "LANGSMITH_TRACING": "false",
    }
    log = log_dir / f"{tool}.log"
    try:
        proc = subprocess.run([sys.executable, str(Path(__file__).with_name("probes.py")), tool],
                              cwd=ROOT, env=environment, capture_output=True, text=True, timeout=90)
        log.write_text(proc.stdout + proc.stderr)
        if proc.returncode == 0:
            detail = json.loads(proc.stdout.strip().splitlines()[-1])
            status = "pass"
        else:
            detail = {"exit_code": proc.returncode, "error": (proc.stderr.strip() or proc.stdout.strip() or "No diagnostic output").splitlines()[-1]}
            status = "fail"
    except subprocess.TimeoutExpired:
        detail, status = {"timeout_seconds": 90}, "fail"
    version = detail.get("version")
    if tool not in SYSTEM_TOOLS:
        try:
            version = importlib.metadata.version(DISTRIBUTIONS.get(tool, tool))
        except importlib.metadata.PackageNotFoundError:
            pass
    return {"tool": tool, "version": version, "status": status,
            "seconds": round(time.monotonic() - started, 3), "detail": detail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("tools", nargs="*", help="Run only these probes, or omit to run all of them")
    parser.add_argument("--group", choices=GROUPS)
    args = parser.parse_args()
    if args.group and args.tools:
        parser.error("Choose a group or explicit probe IDs.")
    tools = GROUPS[args.group] if args.group else args.tools or list(PROBES)
    if unknown := set(tools) - PROBES.keys():
        parser.error("Unknown probe(s): " + ", ".join(sorted(unknown)))
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    logs = args.receipt.parent / (args.receipt.stem + "-logs")
    logs.mkdir(exist_ok=True)
    receipt = {"host": {"architecture": platform.machine(), "os": platform.system(),
                       "macos": platform.mac_ver()[0], "python": platform.python_version()}, "trials": []}
    for tool in tools:
        record = run(tool, logs)
        receipt["trials"].append(record)
        print(tool, record["status"], record["detail"], flush=True)
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    return int(any(row["status"] != "pass" for row in receipt["trials"]))


if __name__ == "__main__":
    sys.exit(main())
