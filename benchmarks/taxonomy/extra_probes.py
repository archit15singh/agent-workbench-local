"""Workflow probes with fixture transports and isolated backing stores."""
import asyncio
import sqlite3


def sqlite_wal(folder):
    path = folder / "wal.sqlite3"
    writer = sqlite3.connect(path)
    reader = sqlite3.connect(path)
    try:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.execute("CREATE TABLE note (value TEXT)")
        writer.execute("INSERT INTO note VALUES ('draft')")
        writer.commit()
        reader.execute("BEGIN")
        writer.execute("UPDATE note SET value='verified'")
        writer.commit()
        # Establish a snapshot and prove a second commit stays invisible until it ends.
        assert reader.execute("SELECT value FROM note").fetchone() == ("verified",)
        writer.execute("UPDATE note SET value='archived'")
        writer.commit()
        assert reader.execute("SELECT value FROM note").fetchone() == ("verified",)
        reader.commit()
        assert reader.execute("SELECT value FROM note").fetchone() == ("archived",)
    finally:
        reader.close()
        writer.close()
    return {"journal_mode": "wal", "reader_snapshot_while_writer_committed": True}


def httpx_probe(_):
    import httpx

    observed = []

    def handle(request):
        observed.append(request.url.path)
        assert request.method == "POST" and b'"model":"fixture"' in request.content
        return httpx.Response(200, json={"response": "HELLO"})

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        reply = client.post("http://127.0.0.1/api/generate", json={"model": "fixture"})
        assert reply.json() == {"response": "HELLO"}
    return {"transport": "mock", "routes": observed}


def ollama_probe(_):
    import httpx
    from ollama import Client

    def handle(request):
        assert request.url.path == "/api/generate" and request.method == "POST"
        return httpx.Response(200, json={"response": "HELLO", "done": True, "eval_count": 2})

    result = Client(host="http://127.0.0.1:11434", transport=httpx.MockTransport(handle)).generate(
        model="fixture", prompt="Output HELLO")
    assert result.response == "HELLO" and result.eval_count == 2
    return {"transport": "mock", "typed_output_tokens": result.eval_count}


def pydantic_probe(_):
    from pydantic import BaseModel, ConfigDict, ValidationError

    class Ticket(BaseModel):
        model_config = ConfigDict(strict=True, extra="forbid")
        ticket: str
        severity: int

    assert Ticket(ticket="ACK-204", severity=2).severity == 2
    try:
        Ticket(ticket="ACK-204", severity="2")
    except ValidationError as error:
        assert error.errors()[0]["loc"] == ("severity",)
        return {"coercion_rejected": True}
    raise AssertionError("String severity passed strict typing")


def fastapi_probe(_):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pydantic import BaseModel, StrictInt

    class Inventory(BaseModel):
        on_hand: StrictInt
        reserved: StrictInt

    app = FastAPI()

    @app.post("/available")
    def available(stock: Inventory):
        return {"available": stock.on_hand - stock.reserved}

    with TestClient(app) as client:
        assert client.post("/available", json={"on_hand": 12, "reserved": 8}).json() == {"available": 4}
        assert client.post("/available", json={"on_hand": 12, "reserved": "8"}).status_code == 422
        assert "/available" in client.get("/openapi.json").json()["paths"]
    return {"available": 4, "invalid_status": 422}


def huey_probe(folder):
    from huey import SqliteHuey

    path = str(folder / "huey.sqlite3")
    producer = SqliteHuey(filename=path)

    @producer.task()
    def available(on_hand, reserved):
        return on_hand - reserved

    result = available(12, 8)
    consumer = SqliteHuey(filename=path)
    # Register the same task on the second instance before decoding its message.
    consumer.task()(available.func)
    task = consumer.dequeue()
    assert task.id == result.id
    consumer.execute(task)
    assert result.get() == 4
    return {"instances": 2, "available": 4}


def queued_stock(on_hand, reserved):
    return on_hand - reserved


def rq_probe(_):
    import fakeredis
    from rq import Queue, SimpleWorker

    connection = fakeredis.FakeRedis()
    queue = Queue(connection=connection)
    job = queue.enqueue(queued_stock, 12, 8)
    worker = SimpleWorker([queue], connection=connection)
    worker.work(burst=True)
    assert job.return_value(refresh=True) == 4
    return {"broker": "fakeredis", "worker": "SimpleWorker", "available": 4}


def celery_probe(_):
    from celery import Celery

    app = Celery("stock", broker="memory://", backend="cache+memory://")
    app.conf.update(task_always_eager=True, task_store_eager_result=True, task_ignore_result=False)
    available = app.task(queued_stock, name="stock.available")
    result = available.delay(12, 8)
    assert result.get(timeout=2) == 4 and app.AsyncResult(result.id).get(timeout=2) == 4
    return {"mode": "eager with memory result backend", "available": 4}


def taskiq_probe(_):
    from taskiq import InMemoryBroker

    async def exercise():
        broker = InMemoryBroker()
        available = broker.task(task_name="stock.available")(queued_stock)
        await broker.startup()
        try:
            handle = await available.kiq(12, 8)
            result = await handle.wait_result(timeout=2)
            assert not result.is_err and result.return_value == 4
        finally:
            await broker.shutdown()

    asyncio.run(exercise())
    return {"broker": "in-memory", "available": 4}


def haystack_probe(_):
    from haystack import Pipeline, component

    @component
    class Draft:
        @component.output_types(ticket=str)
        def run(self, ticket: str):
            return {"ticket": ticket}

    @component
    class Verify:
        @component.output_types(verified=bool)
        def run(self, ticket: str):
            return {"verified": ticket == "ACK-204"}

    pipeline = Pipeline()
    pipeline.add_component("draft", Draft())
    pipeline.add_component("verify", Verify())
    pipeline.connect("draft.ticket", "verify.ticket")
    assert pipeline.run({"draft": {"ticket": "ACK-204"}})["verify"] == {"verified": True}
    assert pipeline.run({"draft": {"ticket": "WRONG"}})["verify"] == {"verified": False}
    return {"components": ["draft", "verify"], "wrong_ticket_rejected": True}


def dspy_probe(_):
    import dspy
    from dspy.utils import DummyLM

    class Extract(dspy.Signature):
        text: str = dspy.InputField()
        ticket: str = dspy.OutputField()

    with dspy.context(lm=DummyLM([{"ticket": "ACK-204"}])):
        assert dspy.Predict(Extract)(text="Ticket ACK-204").ticket == "ACK-204"
    return {"model": "DummyLM", "ticket": "ACK-204"}


def outlines_probe(_):
    from outlines_core.json_schema import build_regex_from_schema

    import json
    import re

    schema = {"type": "object", "properties": {"severity": {"type": "integer"}},
              "required": ["severity"], "additionalProperties": False}
    pattern = build_regex_from_schema(json.dumps(schema))
    assert re.fullmatch(pattern, '{"severity":2}')
    assert not re.fullmatch(pattern, '{"severity":"2"}')
    return {"compiled": "JSON schema to regex", "wrong_type_rejected": True}


PROBES = {
    "sqlite-wal": sqlite_wal, "httpx": httpx_probe, "ollama": ollama_probe,
    "pydantic": pydantic_probe, "fastapi": fastapi_probe, "huey": huey_probe,
    "rq": rq_probe, "celery": celery_probe, "taskiq": taskiq_probe, "haystack-ai": haystack_probe,
    "dspy": dspy_probe, "outlines-core": outlines_probe,
}
