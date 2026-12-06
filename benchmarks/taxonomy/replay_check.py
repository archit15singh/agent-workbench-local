"""Pytest entry point for the existing synthetic strict-score fixture."""
import json
import os
from pathlib import Path

import pytest

from benchmarks.benchmark import CASES, check_draft

REPLAY = json.loads(Path(os.environ["WORKBENCH_REPLAY"]).read_text())
BY_NAME = {entry["name"]: entry for entry in CASES}


@pytest.mark.parametrize("row", REPLAY, ids=lambda row: row["id"])
def test_replay(row):
    assert check_draft(BY_NAME[row["case"]], row["artifact"]) == row["expected_pass"]
