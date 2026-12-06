import json
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput
from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
from inspect_ai.solver import solver

from benchmarks.benchmark import CASES, check_draft

records = json.loads(Path(__file__).with_name("replay.json").read_text())
cases = {case["name"]: case for case in CASES}

@solver
def replay():
    async def solve(state, generate):
        row = state.metadata
        state.output = ModelOutput.from_content("workbench-replay", row["artifact"])
        return state
    return solve

@scorer(metrics=[accuracy()])
def strict():
    async def score(state, target):
        passed = check_draft(cases[state.metadata["case"]], state.output.completion)
        assert passed == state.metadata["expected_pass"]
        return Score(value=CORRECT if passed else INCORRECT)
    return score

@task
def workbench_replay():
    return Task(dataset=[Sample(id=row["id"], input=row["id"], metadata=row) for row in records],
                solver=replay(), scorer=strict())
