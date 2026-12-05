"""Command-line entry point."""

import argparse
import json
import math
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .backend import CliFallback, Demo, Ollama
from .store import Store, WorkerBusy
from .worker import work


def nonempty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("must contain text")
    return value


def bounded_attempts(value):
    number = int(value)
    if not 1 <= number <= 10:
        raise argparse.ArgumentTypeError("must be between 1 and 10")
    return number


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def priority(value):
    number = int(value)
    if not -(1 << 63) <= number < (1 << 63):
        raise argparse.ArgumentTypeError("must fit a signed 64-bit integer")
    return number


def nonnegative(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("must be a finite, nonnegative number")
    return number


def fallback_argv(value):
    try:
        argv = json.loads(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a JSON command array") from exc
    if not isinstance(argv, list) or not argv or any(
        not isinstance(item, str) or "\0" in item for item in argv
    ) or not argv[0]:
        raise argparse.ArgumentTypeError("must be a JSON array of command arguments")
    return argv


def parser():
    cli = argparse.ArgumentParser(description="Durable agent workflows on one shared model")
    cli.add_argument("--db", type=Path, default=Path(".workbench/jobs.sqlite3"))
    commands = cli.add_subparsers(dest="command", required=True)

    submit = commands.add_parser("submit", help="queue a text deliverable and print its job ID")
    source = submit.add_mutually_exclusive_group(required=True)
    source.add_argument("--task", type=nonempty)
    source.add_argument("--file", type=Path, help="UTF-8 task brief")
    submit.add_argument("--priority", type=priority, default=0)
    submit.add_argument("--require", action="append", type=nonempty, default=[],
                        help="case-sensitive literal that must occur in the deliverable")
    submit.add_argument("--scope", type=nonempty, help="opt into memory for this scope")
    submit.add_argument("--attempts", type=bounded_attempts, default=3)

    worker = commands.add_parser("work", help="run ready stages")
    worker.add_argument("--watch", action="store_true", help="wait for future jobs and retries")
    worker.add_argument("--retry-delay", type=nonnegative, default=2)
    worker.add_argument("--url", default=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    worker.add_argument("--model", default="qwen3:4b-instruct")
    worker.add_argument("--context", type=positive_int, default=4096)
    worker.add_argument("--output-tokens", type=positive_int, default=1024)
    worker.add_argument("--timeout", type=positive_int, default=180)
    worker.add_argument("--fallback-cli", type=fallback_argv, metavar="JSON_ARGV")

    commands.add_parser("list", help="show job states")
    commands.add_parser("demo", help="run a sample with a fixed backend in a temporary database")
    for name, help_text in [
        ("show", "show the job and all completed checkpoints as JSON"),
        ("artifact", "print the developer draft for a successful job"),
        ("retry", "resume a failed job from its last checkpoint"),
    ]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument("id", type=positive_int)
    memory = commands.add_parser("memory", help="read saved notes for a scope")
    memory.add_argument("scope", type=nonempty)
    return cli


def print_json(value):
    print(json.dumps(value, indent=2, ensure_ascii=False))


def serve(store, args):
    url = args.url if "://" in args.url else f"http://{args.url}"
    if not url.startswith(("http://", "https://")):
        raise ValueError("Ollama URL must use HTTP or HTTPS")
    backend = Ollama(url, args.model, args.context, args.output_tokens, args.timeout)
    if args.fallback_cli:
        backend = CliFallback(backend, args.fallback_cli, args.timeout)
    work(store, backend, watch=args.watch, retry_delay=args.retry_delay,
         report=lambda line: print(line, file=sys.stderr, flush=True))


def run_demo():
    with TemporaryDirectory(prefix="workbench-demo-") as folder:
        with closing(Store(Path(folder) / "demo.sqlite3")) as store:
            job = store.enqueue("Write a three-step backup runbook.", 0, ["restoring"], "demo", 3)
            work(store, Demo())
            report = store.show(job)
            print_json(report)
            return 0 if report["state"] == "succeeded" else 1


def dispatch(store, args):
    match args.command:
        case "submit":
            task = args.task if args.file is None else args.file.read_text(encoding="utf-8")
            if not task.strip():
                raise ValueError("task brief is empty")
            print(store.enqueue(task, args.priority, args.require, args.scope, args.attempts))
        case "work":
            serve(store, args)
        case "list":
            print_json(store.list_jobs())
        case "show":
            print_json(store.show(args.id))
        case "artifact":
            job = store.show(args.id)
            if job["state"] != "succeeded":
                raise ValueError(f'job {args.id} is {job["state"]}; use show to inspect its draft')
            print(next(item["output"] for item in job["checkpoints"]
                       if item["role"] == "developer"))
        case "retry":
            if not store.requeue(args.id):
                raise ValueError(f"job {args.id} is missing or is not failed")
        case "memory":
            print_json(store.notes(args.scope))
    return 0


def main():
    args = parser().parse_args()
    try:
        if args.command == "demo":
            return run_demo()
        with closing(Store(args.db)) as store:
            return dispatch(store, args)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, WorkerBusy, sqlite3.Error) as exc:
        print(f"workbench: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
