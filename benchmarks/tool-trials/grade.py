from benchmarks.benchmark import CASES, check_draft

def get_assert(output, context):
    sample = next(case for case in CASES if case["name"] == context["vars"]["case"])
    passed = check_draft(sample, output)
    return {"pass": passed, "score": float(passed),
            "reason": "Deterministic Workbench format and answer check"}
