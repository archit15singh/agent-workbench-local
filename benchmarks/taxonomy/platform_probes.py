"""Durability, artifact inspection, and build verification probes."""
import asyncio
import hashlib
import importlib.metadata
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def dbos_probe(folder):
    from dbos import DBOS, SetWorkflowID

    calls = 0

    @DBOS.step()
    def available():
        nonlocal calls
        calls += 1
        return 12 - 8

    @DBOS.workflow()
    def stock():
        return available()

    DBOS(config={"name": "taxonomy-stock", "system_database_url": f"sqlite:///{folder / 'dbos.sqlite3'}",
                 "enable_otlp": False, "admin_server": False})
    DBOS.launch()
    try:
        with SetWorkflowID("synthetic-stock"):
            assert stock() == 4
        with SetWorkflowID("synthetic-stock"):
            assert stock() == 4
        assert calls == 1
    finally:
        DBOS.destroy()
    return {"backend": "SQLite", "workflows_requested": 2, "step_calls": calls}


def prefect_probe(folder):
    os.environ["PREFECT_HOME"] = str(folder)
    os.environ["PREFECT_SERVER_ANALYTICS_ENABLED"] = "false"
    os.environ["PREFECT_API_URL"] = ""
    from prefect import flow, task
    from prefect.testing.utilities import prefect_test_harness

    calls = 0

    @task(retries=1)
    def available():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("synthetic transient failure")
        return 12 - 8

    @flow
    def stock():
        return available()

    with prefect_test_harness():
        assert stock() == 4 and calls == 2
    return {"backend": "ephemeral test API", "task_attempts": calls, "available": 4}


def temporal_probe(folder):
    from temporalio.testing import WorkflowEnvironment
    from temporalio.worker import UnsandboxedWorkflowRunner, Worker

    from temporal_fixture import Stock

    async def exercise():
        async with await WorkflowEnvironment.start_time_skipping(download_dest_dir=str(folder)) as env:
            async with Worker(env.client, task_queue="stock-fixture", workflows=[Stock],
                              workflow_runner=UnsandboxedWorkflowRunner()):
                value = await env.client.execute_workflow(Stock.run, 12, id="test-stock", task_queue="stock-fixture")
                assert value == 4

    asyncio.run(exercise())
    return {"backend": "time-skipping test server", "scheduled_timer_seconds": 60, "available": 4}


def tokenizers_probe(folder):
    from tokenizers import Tokenizer, models, pre_tokenizers, trainers

    training = ["restore backup archive", "invoice subtotal cents", "route ticket finance"]
    tokenizer = Tokenizer(models.WordLevel(unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.train_from_iterator(training, trainers.WordLevelTrainer(special_tokens=["[UNK]"]))
    fixture = folder / "tokenizer.json"
    tokenizer.save(str(fixture))
    reopened = Tokenizer.from_file(str(fixture))
    encoded = reopened.encode("restore backup")
    assert reopened.decode(encoded.ids) == "restore backup"
    return {"token_count": len(encoded.ids), "decoded_after_reload": "restore backup"}


def sentencepiece_probe(folder):
    import sentencepiece as sp

    corpus = folder / "corpus.txt"
    corpus.write_text("restore the backup\nverify the archive\nroute the invoice\n" * 10)
    prefix = folder / "sentencepiece"
    sp.SentencePieceTrainer.train(input=str(corpus), model_prefix=str(prefix), vocab_size=25,
                                 model_type="unigram", minloglevel=2, num_threads=1)
    processor = sp.SentencePieceProcessor(model_file=str(prefix.with_suffix(".model")))
    ids = processor.encode("restore the backup")
    assert ids and processor.decode(ids) == "restore the backup"
    return {"token_count": len(ids), "decoded_after_reload": "restore the backup"}


def uv_probe(folder):
    uv = os.environ["WORKBENCH_UV"]
    (folder / "pyproject.toml").write_text(
        '[project]\nname="fixture-ranking"\nversion="0.1.0"\nrequires-python=">=3.13"\n'
        'dependencies=["rank-bm25==0.2.2"]\n')
    subprocess.run([uv, "lock", "--python", sys.executable], cwd=folder, check=True, capture_output=True)
    # Warm the artifact cache, then sync a different environment without network.
    checks = []
    for env_name, offline in (("first", []), ("second", ["--offline"])):
        env = {**os.environ, "UV_PROJECT_ENVIRONMENT": str(folder / env_name)}
        subprocess.run([uv, "sync", "--locked", *offline, "--python", sys.executable],
                       cwd=folder, env=env, check=True, capture_output=True)
        code = "import importlib.metadata as m; import rank_bm25; print(m.version('rank-bm25'))"
        checks.append(subprocess.check_output([folder / env_name / "bin/python", "-c", code], text=True).strip())
    assert checks == ["0.2.2", "0.2.2"]
    return {"version": subprocess.check_output([uv, "--version"], text=True).strip(),
            "online_and_offline_version": checks[0],
            "lock_sha256": hashlib.sha256((folder / "uv.lock").read_bytes()).hexdigest()}


def piptools_probe(folder):
    req = folder / "requirements.in"
    req.write_text("tenacity==9.2.1\n")
    out = folder / "requirements.txt"
    subprocess.run([sys.executable, "-m", "piptools", "compile", "--generate-hashes",
                    "--output-file", out, req], check=True, capture_output=True)
    assert "tenacity==9.2.1" in out.read_text() and "--hash=sha256:" in out.read_text()
    wheel = folder / "download"
    subprocess.run([sys.executable, "-m", "pip", "download", "--require-hashes", "--no-deps",
                    "--dest", wheel, "-r", out], check=True, capture_output=True)
    assert len(list(wheel.glob("tenacity-*.whl"))) == 1
    return {"version": importlib.metadata.version("pip-tools"), "hashed_wheels_verified": 1}


def distribution_probe(folder):
    subprocess.run([sys.executable, "-m", "build", "--outdir", folder, ROOT],
                   check=True, capture_output=True, text=True)
    wheels = list(folder.glob("agent_workbench_local-*.whl"))
    sources = list(folder.glob("agent_workbench_local-*.tar.gz"))
    assert len(wheels) == len(sources) == 1
    subprocess.run([sys.executable, "-m", "twine", "check", *wheels, *sources],
                   check=True, capture_output=True, text=True)
    install = folder / "install"
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", install, *wheels],
                   check=True, capture_output=True)
    execution = subprocess.check_output([sys.executable, "-m", "workbench", "--help"],
                                        cwd=folder, env={**os.environ, "PYTHONPATH": str(install)}, text=True)
    assert "usage:" in execution.lower() and "submit" in execution
    return {"artifacts": [wheels[0].name, sources[0].name], "verified_by": "twine check",
            "installed_entry_point": "python -m workbench --help",
            "twine_version": importlib.metadata.version("twine")}


PROBES = {
    "dbos": dbos_probe, "prefect": prefect_probe, "temporalio": temporal_probe,
    "tokenizers": tokenizers_probe, "sentencepiece": sentencepiece_probe,
    "uv": uv_probe, "pip-tools": piptools_probe, "build": distribution_probe,
}
