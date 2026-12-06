"""Deterministic retrieval, resource, and scoring probes."""
import os
from pathlib import Path
import subprocess
import sys


def psutil_probe(_):
    import psutil

    child = subprocess.Popen([sys.executable, "-u", "-c",
                              "data=bytearray(8*1024**2); print(len(data)); input()"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == str(8 * 1024**2)
        rss = psutil.Process(child.pid).memory_info().rss
        assert rss >= 8 * 1024**2 and psutil.disk_usage(str(Path.cwd())).free > 0
    finally:
        child.communicate("\n", timeout=5)
    return {"child_buffer_mib": 8, "child_rss_mib": round(rss / 2**20, 2)}


def splitters_probe(_):
    from langchain_text_splitters import MarkdownHeaderTextSplitter

    splitter = MarkdownHeaderTextSplitter([("#", "section")])
    notes = splitter.split_text("# Backup\nRestore café archive.\n\n# Routing\nSend ticket ACK-204.")
    assert [item.metadata for item in notes] == [{"section": "Backup"}, {"section": "Routing"}]
    assert "café" in notes[0].page_content and "ACK-204" in notes[1].page_content
    return {"chunks": 2, "metadata_preserved": True, "identifiers_preserved": True}


def ragas_probe(_):
    os.environ["RAGAS_DO_NOT_TRACK"] = "true"
    from ragas import SingleTurnSample
    from ragas.metrics import IDBasedContextPrecision

    metric = IDBasedContextPrecision()
    scores = [float(metric.single_turn_score(SingleTurnSample(retrieved_context_ids=ids,
                                                              reference_context_ids=["backup"])))
              for ids in (["backup"], ["backup", "invoice"], ["invoice"])]
    assert scores == [1.0, 0.5, 0.0]
    return {"metric": "IDBasedContextPrecision", "scores": scores, "model_calls": 0}


def deepeval_probe(_):
    os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
    from deepeval.metrics import ExactMatchMetric
    from deepeval.test_case import LLMTestCase

    metric = ExactMatchMetric()
    scores = [metric.measure(LLMTestCase(input="Which ticket?", actual_output=value,
                                         expected_output="ACK-204"), _show_indicator=False)
              for value in ("ACK-204", "WRONG")]
    assert scores == [1.0, 0.0]
    return {"metric": "ExactMatchMetric", "scores": scores, "model_calls": 0}


def duckdb_vss_probe(folder):
    import duckdb

    with duckdb.connect(config={"extension_directory": str(folder)}) as db:
        db.execute("INSTALL vss")
        db.execute("LOAD vss")
        db.execute("CREATE TABLE notes (label VARCHAR, embedding FLOAT[2])")
        db.execute("INSERT INTO notes VALUES ('backup', [1,0]), ('invoice', [0,1]), ('routing', [-1,0])")
        db.execute("CREATE INDEX note_vss ON notes USING HNSW (embedding)")
        sql = "SELECT label FROM notes ORDER BY array_distance(embedding,[1,0]::FLOAT[2]) LIMIT 1"
        assert db.execute(sql).fetchone() == ("backup",)
        plan = db.execute("EXPLAIN " + sql).fetchone()[1]
        assert "hnsw index scan" in plan.casefold() or "hnsw_index_scan" in plan.casefold()
    return {"index": "HNSW", "first": "backup"}


PROBES = {
    "psutil": psutil_probe, "langchain-text-splitters": splitters_probe, "ragas": ragas_probe,
    "deepeval": deepeval_probe, "duckdb-vss": duckdb_vss_probe,
}
