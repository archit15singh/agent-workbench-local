"""Small standalone tool probes. Invoke each in a new Python process."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from extra_probes import PROBES as EXTRA_PROBES
from native_probes import PROBES as NATIVE_PROBES
from platform_probes import PROBES as PLATFORM_PROBES
from quality_probes import PROBES as QUALITY_PROBES

ROOT = Path(__file__).resolve().parents[2]
REPLAY = ROOT / "benchmarks/tool-trials/replay.json"
MODEL = "workbench-qwen"
SAY_HELLO = "Write exactly HELLO with no punctuation or Markdown."
URL = "http://127.0.0.1:11524/v1"
VECTORS = [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]]
IDS = ["backup", "invoice", "routing"]
TICKET = {"ticket": "ACK-204", "severity": 2}
SCHEMA = {
    "type": "object",
    "properties": {"ticket": {"type": "string"}, "severity": {"type": "integer"}},
    "required": ["ticket", "severity"],
    "additionalProperties": False,
}


def hub(_):
    from huggingface_hub import HfApi

    revision = "c1899de289a04d12100db370d81485cdf75e47ca"
    info = HfApi().model_info("Qwen/Qwen3-0.6B", revision=revision, token=False, timeout=15)
    assert info.sha == revision and any(file.rfilename == "tokenizer.json" for file in info.siblings)
    return {"repository": info.id, "revision": revision}


def safetensors(folder):
    import numpy as np
    from safetensors.numpy import load_file, save_file

    tensor = np.arange(12, dtype=np.float32).reshape(3, 4)
    path = folder / "fixture.safetensors"
    save_file({"weights": tensor}, path)
    assert np.array_equal(load_file(path)["weights"], tensor)
    return {"shape": list(tensor.shape), "bytes": path.stat().st_size}


def gguf(_):
    from gguf import GGUFReader

    reader = GGUFReader(os.environ["WORKBENCH_GGUF"])
    architecture = reader.get_field("general.architecture").contents()
    kinds = sorted({tensor.tensor_type.name for tensor in reader.tensors})
    assert architecture == "qwen3" and "Q4_K" in kinds
    return {"architecture": architecture, "tensor_count": len(reader.tensors), "tensor_types": kinds}


def llama_bench(_):
    command = [os.environ["WORKBENCH_LLAMA_BENCH"], "-m", os.environ["WORKBENCH_GGUF"],
               "-p", "128", "-n", "32", "-r", "2", "-ngl", "99", "-o", "json"]
    rows = json.loads(subprocess.check_output(command, text=True, timeout=60))
    assert len(rows) == 2 and all(row["avg_ts"] > 0 for row in rows)
    return {"measurements": [{"prefill_tokens": row["n_prompt"], "generated_tokens": row["n_gen"],
                              "mean_tokens_per_second": round(row["avg_ts"], 2)} for row in rows]}


def sqlite_queue(folder):
    from contextlib import closing

    from workbench.store import Store

    path = folder / "queue.sqlite3"
    with closing(Store(path)) as store:
        low = store.enqueue("Low priority", 1, [], "synthetic", 2)
        high = store.enqueue("High priority", 5, [], "synthetic", 2)
    with closing(Store(path)) as reopened:
        assert reopened.claim()["id"] == high and reopened.claim()["id"] == low
    return {"claims_after_reopen": ["priority 5", "priority 1"]}


def aiosqlite(folder):
    import aiosqlite

    async def exercise():
        path = folder / "async.sqlite3"
        async with aiosqlite.connect(path) as db:
            await db.execute("CREATE TABLE event (value INTEGER)")
            await db.execute("INSERT INTO event VALUES (?)", (4,))
            await db.commit()
        async with aiosqlite.connect(path) as db:
            async with db.execute("SELECT value FROM event") as cursor:
                assert await cursor.fetchone() == (4,)

    asyncio.run(exercise())
    return {"committed_value_after_reopen": 4}


def diskcache(folder):
    from diskcache import Cache

    with Cache(str(folder)) as cache:
        assert cache.add("job", TICKET)
        assert not cache.add("job", {})
    with Cache(str(folder)) as reopened:
        assert reopened["job"] == TICKET
    return {"first_write_wins": True, "reopened": TICKET}


def tenacity(_):
    from tenacity import retry, stop_after_attempt, wait_none

    attempts = 0

    @retry(stop=stop_after_attempt(3), wait=wait_none())
    def transient():
        nonlocal attempts
        attempts += 1
        if attempts <= 2:
            raise ValueError("fixture retry")
        return "ACK-204"

    assert transient() == "ACK-204" and attempts == 3
    return {"attempts": attempts}


def transitions(_):
    from transitions import Machine

    machine = Machine(states=["queued", "drafted", "verified"], initial="queued", auto_transitions=False)
    machine.add_transition("draft", "queued", "drafted")
    machine.add_transition("verify", "drafted", "verified", conditions=lambda: 12 - 8 == 4)
    assert machine.draft() and machine.verify() and machine.state == "verified"
    return {"final_state": machine.state}


def llamaindex_workflows(_):
    from workflows import Context, Workflow, step
    from workflows.events import Event, StartEvent, StopEvent

    class Draft(Event):
        ticket: str

    class StockWorkflow(Workflow):
        @step
        async def draft(self, event: StartEvent) -> Draft:
            return Draft(ticket=event.ticket)

        @step
        async def verify(self, context: Context, event: Draft) -> StopEvent:
            return StopEvent(result=f"VERIFIED: {event.ticket}")

    async def exercise():
        assert await StockWorkflow(timeout=5).run(ticket="ACK-204") == "VERIFIED: ACK-204"

    asyncio.run(exercise())
    return {"steps": ["draft", "verify"]}


def fastmcp(_):
    from fastmcp import Client, FastMCP

    server = FastMCP("stock")

    @server.tool
    def available(on_hand: int, reserved: int) -> dict[str, int]:
        return {"available": on_hand - reserved}

    async def exercise():
        async with Client(server) as client:
            assert [tool.name for tool in await client.list_tools()] == ["available"]
            result = await client.call_tool("available", {"on_hand": 12, "reserved": 8})
            assert result.structured_content == {"available": 4}

    asyncio.run(exercise())
    return {"transport": "in-process MCP", "available": 4}


def rank_bm25(_):
    from rank_bm25 import BM25Okapi

    corpus = ["restore backup archive", "invoice subtotal fee", "route ticket finance",
              "notify before dispatch", "release on friday"]
    scores = BM25Okapi([doc.split() for doc in corpus]).get_scores(["restore", "backup"])
    assert scores.argmax() == 0 and scores[0] > 0
    return {"first": corpus[0]}


def rapidfuzz(_):
    from rapidfuzz import process

    match, score, _ = process.extractOne("bakcup", IDS)
    assert match == "backup" and score > 70
    return {"first": match, "score": round(score, 2)}


def tantivy(folder):
    import tantivy as library

    builder = library.SchemaBuilder()
    builder.add_text_field("body", stored=True)
    index = library.Index(builder.build(), path=str(folder))
    writer = index.writer()
    writer.add_document(library.Document(body="restore backup"))
    writer.add_document(library.Document(body="invoice calculation"))
    writer.commit()
    index.reload()
    query = index.parse_query("restore", ["body"])
    searcher = index.searcher()
    [(_, address)] = searcher.search(query, 5).hits
    assert searcher.doc(address).to_dict()["body"] == ["restore backup"]
    return {"first": "restore backup"}


def duckdb(_):
    import duckdb as library

    with library.connect() as db:
        rows = db.execute("SELECT engine, count(*), sum(passed::INT) FROM "
                          "(VALUES ('local', TRUE), ('local', FALSE), ('replay', TRUE)) t(engine, passed) "
                          "GROUP BY engine ORDER BY engine").fetchall()
    assert rows == [("local", 2, 1), ("replay", 1, 1)]
    return {"groups": rows}


def chroma(folder):
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(path=str(folder), settings=Settings(anonymized_telemetry=False))
    collection = client.create_collection("notes", embedding_function=None)
    collection.add(ids=IDS, embeddings=VECTORS)
    first = collection.query(query_embeddings=[VECTORS[0]], n_results=1)["ids"][0][0]
    assert first == "backup"
    return {"first": first, "vectors": len(VECTORS)}


def lancedb(folder):
    import lancedb as library

    db = library.connect(str(folder))
    db.create_table("notes", data=[{"id": key, "vector": vec} for key, vec in zip(IDS, VECTORS)])
    table = library.connect(str(folder)).open_table("notes")
    first = table.search(VECTORS[0]).limit(1).to_list()[0]["id"]
    assert first == "backup"
    return {"first_after_reopen": first}


def qdrant(folder):
    from qdrant_client import QdrantClient, models

    with closing(QdrantClient(path=str(folder))) as client:
        client.create_collection("notes", vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE))
        client.upsert("notes", [models.PointStruct(id=index, vector=vec, payload={"name": name})
                                for index, (name, vec) in enumerate(zip(IDS, VECTORS))])
    with closing(QdrantClient(path=str(folder))) as client:
        result = client.query_points("notes", query=VECTORS[0], limit=1)
        first = result.points[0].payload["name"]
    assert first == "backup"
    return {"first_after_reopen": first}


def jsonschema(_):
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(SCHEMA)
    validator.validate(TICKET)
    invalid = [{"ticket": "ACK-204"}, {"ticket": "ACK-204", "severity": "2"}, {**TICKET, "extra": True}]
    assert all(not validator.is_valid(item) for item in invalid)
    return {"valid": 1, "invalid_rejected": len(invalid)}


def hypothesis(_):
    from hypothesis import given, settings, strategies as st

    from benchmarks.benchmark import CASES, check_draft

    case = next(item for item in CASES if item["name"] == "routing")
    expected = case["expected"]

    @settings(max_examples=30, derandomize=True, database=None)
    @given(st.permutations(list(expected)), st.sampled_from([None, 0, 1, 4, "\t"]))
    def property_check(keys, indent):
        value = {key: expected[key] for key in keys}
        assert check_draft(case, json.dumps(value, indent=indent))
        assert not check_draft(case, json.dumps({**value, keys[0]: "Other"}, indent=indent))

    property_check()
    return {"property": "JSON field order and indentation preserve grading, incorrect routes fail",
            "example_budget": 30}


def pytest_replay(folder):
    import shutil

    shutil.copyfile(Path(__file__).with_name("replay_check.py"), folder / "test_replay.py")
    output = subprocess.check_output([sys.executable, "-m", "pytest", "-q", str(folder / "test_replay.py")],
                                     text=True, env={**os.environ, "WORKBENCH_REPLAY": str(REPLAY),
                                                     "PYTHONPATH": str(ROOT)})
    assert "24 passed" in output
    return {"grades_matched": 24}


def client():
    from openai import OpenAI

    return OpenAI(api_key="local-placeholder", base_url=URL, max_retries=0, timeout=20)


def openai_client(_):
    with client() as api:
        reply = api.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": SAY_HELLO}],
            max_tokens=32, temperature=0,
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )
    answer = reply.choices[0].message.content
    assert answer and answer.strip() == "HELLO", repr(answer)
    return {"route": "local chat completions", "answer": "HELLO"}


def instructor(_):
    import instructor as library
    from pydantic import BaseModel, StrictInt

    class Receipt(BaseModel):
        ticket: str
        severity: StrictInt

    with client() as api:
        structured = library.from_openai(api, mode=library.Mode.JSON_SCHEMA)
        value = structured.chat.completions.create(
            model=MODEL, response_model=Receipt, max_retries=1, max_tokens=128, temperature=0,
            messages=[{"role": "user", "content": "Output ticket ACK-204 and numeric severity 2."}],
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )
    assert value.model_dump() == TICKET
    return {"route": "local JSON schema", "receipt": value.model_dump()}


def openai_agents(_):
    from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, Runner, RunConfig
    from openai import AsyncOpenAI

    async def exercise():
        async with AsyncOpenAI(api_key="local-placeholder", base_url=URL, max_retries=0, timeout=20) as api:
            model = OpenAIChatCompletionsModel(model=MODEL, openai_client=api)
            agent = Agent(name="Verifier", model=model, model_settings=ModelSettings(
                max_tokens=32, temperature=0, extra_body={"chat_template_kwargs": {"enable_thinking": False}}))
            reply = await Runner.run(agent, SAY_HELLO, max_turns=1,
                                     run_config=RunConfig(tracing_disabled=True))
            assert reply.final_output and reply.final_output.strip() == "HELLO", repr(reply.final_output)

    asyncio.run(exercise())
    return {"route": "local chat completions", "answer": "HELLO", "turns": 1}


def smolagents(_):
    from smolagents import OpenAIServerModel

    model = OpenAIServerModel(model_id=MODEL, api_base=URL, api_key="local-placeholder",
                              temperature=0, max_tokens=32,
                              extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    reply = model.generate([{"role": "user", "content": [{"type": "text", "text": SAY_HELLO}]}])
    assert reply.content and reply.content.strip() == "HELLO", repr(reply.content)
    return {"route": "local chat completions", "answer": "HELLO"}


def otlp_export(_):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            assert self.path == "/v1/traces"
            message = ExportTraceServiceRequest.FromString(self.rfile.read(int(self.headers["Content-Length"])))
            received.extend(span for item in message.resource_spans for scope in item.scope_spans
                            for span in scope.spans)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            provider = TracerProvider()
            exporter = OTLPSpanExporter(endpoint=f"http://127.0.0.1:{server.server_port}/v1/traces", timeout=3)
            provider.add_span_processor(SimpleSpanProcessor(exporter))
            tracer = provider.get_tracer("workbench-taxonomy")
            with tracer.start_as_current_span("job"):
                with tracer.start_as_current_span("developer"):
                    pass
            provider.shutdown()
        finally:
            server.shutdown()
            thread.join()
    child, parent = received
    assert child.name == "developer" and parent.name == "job" and child.parent_span_id == parent.span_id
    return {"transport": "OTLP HTTP protobuf", "spans_received": len(received), "parent_link": True}


CORE_PROBES = {
    "huggingface-hub": hub, "safetensors": safetensors, "gguf": gguf, "llama-bench": llama_bench,
    "sqlite-queue": sqlite_queue, "aiosqlite": aiosqlite, "diskcache": diskcache,
    "tenacity": tenacity, "transitions": transitions, "llama-index-workflows": llamaindex_workflows,
    "fastmcp": fastmcp, "rank-bm25": rank_bm25, "rapidfuzz": rapidfuzz, "tantivy": tantivy,
    "duckdb": duckdb, "chromadb": chroma, "lancedb": lancedb, "qdrant-client": qdrant,
    "jsonschema": jsonschema, "hypothesis": hypothesis, "pytest": pytest_replay,
    "otlp-http": otlp_export, "duckdb-vss": QUALITY_PROBES["duckdb-vss"], **NATIVE_PROBES,
}
HTTP_PROBES = {
    "openai": openai_client, "instructor": instructor, "openai-agents": openai_agents, "smolagents": smolagents,
}
WORKFLOW_QUALITY_PROBES = {
    **EXTRA_PROBES, **PLATFORM_PROBES,
    **{key: probe for key, probe in QUALITY_PROBES.items() if key != "duckdb-vss"},
}
PROBES = {**CORE_PROBES, **HTTP_PROBES, **WORKFLOW_QUALITY_PROBES}
GROUPS = {
    "core": list(CORE_PROBES),
    "local-http": list(HTTP_PROBES),
    "workflow-quality": list(WORKFLOW_QUALITY_PROBES),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", choices=PROBES)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="workbench-probe-") as name:
        print(json.dumps(PROBES[args.probe](Path(name))))
