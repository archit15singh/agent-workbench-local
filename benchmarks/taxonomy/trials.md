# Executed probe receipts

The final run passed all 55 checks below. Each check is a narrow capability test. Duration includes Python startup or local service startup where applicable.

Early retries corrected fixture issues, including a Qdrant client lifecycle, the Jaeger readiness route, and the DuckDB plan display. Three local SDK prompts returned a different answer on the first wording. The final run used the exact-token prompt shared with the earlier GGUF sanity check. The callers and tools stayed on loopback.

Synthetic microbenchmarks and model-free correctness checks describe different workloads. The raw receipt records versions and measured values. [Results JSON](../results/recursive-tool-trials.json) · [Taxonomy and reproduction](README.md)

## Core

### huggingface-hub

**Pass** · 2.6.0 · 0.520 s. repository = "Qwen/Qwen3-0.6B", revision = "c1899de289a04d12100db370d81485cdf75e47ca".

### safetensors

**Pass** · 0.8.0 · 0.144 s. shape = [3, 4], bytes = 120.

### gguf

**Pass** · 0.19.0 · 4.936 s. architecture = "qwen3", tensor count = 311, tensor types = ["F32", "Q4_K", "Q6_K"].

### llama-bench

**Pass** · 0.656 s. measurements = [{"prefill_tokens": 128, "generated_tokens": 0, "mean_tokens_per_second": 7903.62}, {"prefill_tokens": 0, "generated_tokens": 32, "mean_tokens_per_second": 247.56}].

### sqlite-queue

**Pass** · 0.112 s. claims after reopen = ["priority 5", "priority 1"].

### aiosqlite

**Pass** · 0.22.1 · 0.109 s. committed value after reopen = 4.

### diskcache

**Pass** · 5.6.3 · 0.114 s. first write wins = true, reopened = {"ticket": "ACK-204", "severity": 2}.

### tenacity

**Pass** · 9.2.1 · 0.105 s. attempts = 3.

### transitions

**Pass** · 0.9.3 · 0.106 s. final state = "verified".

### llama-index-workflows

**Pass** · 2.26.1 · 0.255 s. steps = ["draft", "verify"].

### fastmcp

**Pass** · 4.2.7 · 0.893 s. transport = "in-process MCP", available = 4.

### rank-bm25

**Pass** · 0.2.2 · 0.144 s. first = "restore backup archive".

### rapidfuzz

**Pass** · 3.14.7 · 0.117 s. first = "backup", score = 83.33.

### tantivy

**Pass** · 0.27.0 · 0.256 s. first = "restore backup".

### duckdb

**Pass** · 2.0.1 · 0.237 s. groups = [["local", 2, 1], ["replay", 1, 1]].

### chromadb

**Pass** · 1.5.9 · 0.912 s. first = "backup", vectors = 3.

### lancedb

**Pass** · 0.42.1 · 1.030 s. first after reopen = "backup".

### qdrant-client

**Pass** · 1.20.0 · 0.591 s. first after reopen = "backup".

### jsonschema

**Pass** · 4.26.0 · 0.139 s. valid = 1, invalid rejected = 3.

### hypothesis

**Pass** · 6.170.29 · 0.232 s. property = "JSON field order and indentation preserve grading, incorrect routes fail", example budget = 30.

### pytest

**Pass** · 9.2.0 · 0.461 s. grades matched = 24.

### otlp-http

**Pass** · 1.46.1 · 0.694 s. transport = "OTLP HTTP protobuf", spans received = 2, parent link = true.

### duckdb-vss

**Pass** · 2.0.1 · 1.406 s. index = "HNSW", first = "backup".

### mistralrs

**Pass** · mistralrs 0.9.5 · 1.528 s. mode = "one-shot GGUF", answer = "HELLO".

### jaeger

**Pass** · jaeger version v2.23.0 · 5.854 s. transport = "OTLP HTTP", readback = ["job", "developer"], parent link = true.

### llama-imatrix

**Pass** · 0.983 s. chunks = 1, tensor count = 784, bytes = 2360064, input = "synthetic calibration text".

### llama-perplexity

**Pass** · 0.565 s. chunks = 1, perplexity = 1.0366, input = "synthetic smoke text".

## Workflow and quality

### sqlite-wal

**Pass** · 0.111 s. journal mode = "wal", reader snapshot while writer committed = true.

### httpx

**Pass** · 0.29.0 · 0.163 s. transport = "mock", routes = ["/api/generate"].

### ollama

**Pass** · 0.6.5 · 0.354 s. transport = "mock", typed output tokens = 2.

### pydantic

**Pass** · 2.14.4 · 0.173 s. coercion rejected = true.

### fastapi

**Pass** · 0.165.2 · 0.320 s. available = 4, invalid status = 422.

### huey

**Pass** · 3.5.4 · 0.282 s. instances = 2, available = 4.

### rq

**Pass** · 3.0.1 · 0.281 s. broker = "fakeredis", worker = "SimpleWorker", available = 4.

### celery

**Pass** · 5.7.0 · 0.213 s. mode = "eager with memory result backend", available = 4.

### taskiq

**Pass** · 0.13.0 · 0.569 s. broker = "in-memory", available = 4.

### haystack-ai

**Pass** · 3.5.0 · 1.154 s. components = ["draft", "verify"], wrong ticket rejected = true.

### dspy

**Pass** · 3.5.0 · 0.511 s. model = "DummyLM", ticket = "ACK-204".

### outlines-core

**Pass** · 0.2.14 · 0.115 s. compiled = "JSON schema to regex", wrong type rejected = true.

### dbos

**Pass** · 3.7.0 · 1.487 s. backend = "SQLite", workflows requested = 2, step calls = 1.

### prefect

**Pass** · 3.9.6 · 8.874 s. backend = "ephemeral test API", task attempts = 2, available = 4.

### temporalio

**Pass** · 1.37.0 · 1.543 s. backend = "time-skipping test server", scheduled timer seconds = 60, available = 4.

### tokenizers

**Pass** · 0.23.3 · 0.196 s. token count = 2, decoded after reload = "restore backup".

### sentencepiece

**Pass** · 0.2.3 · 0.126 s. token count = 17, decoded after reload = "restore the backup".

### uv

**Pass** · uv 0.13.13 (f213d1e48 2026-12-04 aarch64-apple-darwin) · 1.306 s. online and offline version = "0.2.2", lock sha256 = "21d730f57b529be13d778e2182a42365506fcdf683be70cecf6bc65b46787393".

### pip-tools

**Pass** · 7.7.0 · 0.886 s. hashed wheels verified = 1.

### build

**Pass** · 1.6.1 · 3.141 s. artifacts = ["agent_workbench_local-0.1.0-py3-none-any.whl", "agent_workbench_local-0.1.0.tar.gz"], verified by = "twine check", installed entry point = "python -m workbench --help", twine version = "7.0.0".

### psutil

**Pass** · 7.2.2 · 0.270 s. child buffer mib = 8, child rss mib = 20.58.

### langchain-text-splitters

**Pass** · 1.2.0 · 0.371 s. chunks = 2, metadata preserved = true, identifiers preserved = true.

### ragas

**Pass** · 0.4.4 · 1.828 s. metric = "IDBasedContextPrecision", scores = [1.0, 0.5, 0.0], model calls = 0.

### deepeval

**Pass** · 4.3.7 · 1.108 s. metric = "ExactMatchMetric", scores = [1.0, 0.0], model calls = 0.

## Loopback model clients

### openai

**Pass** · 3.65.0 · 0.899 s. route = "local chat completions", answer = "HELLO".

### instructor

**Pass** · 1.18.0 · 1.181 s. route = "local JSON schema", receipt = {"ticket": "ACK-204", "severity": 2}.

### openai-agents

**Pass** · 0.26.2 · 0.825 s. route = "local chat completions", answer = "HELLO", turns = 1.

### smolagents

**Pass** · 1.26.0 · 0.834 s. route = "local chat completions", answer = "HELLO".
