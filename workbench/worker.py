"""Role prompts, deterministic acceptance checks, and the worker loop."""

import json
import time

from .backend import InferenceError

ROLES = ("researcher", "developer", "reviewer", "tester", "evaluator", "memory")
CONTEXT_FIELDS = {
    "researcher": (),
    "developer": ("researcher",),
    "reviewer": ("developer",),
    "evaluator": ("developer", "reviewer", "tester"),
    "memory": ("reviewer", "tester", "evaluator"),
}
PROMPTS = {
    "researcher": (
        "Identify constraints, assumptions, and a practical approach. "
        "Use the supplied brief and prior notes. Write at most five short bullets."
    ),
    "developer": (
        "Return the finished text artifact only. Follow the task and include each required "
        "literal exactly as given. Use relevant findings from the researcher."
    ),
    "reviewer": (
        "Review the draft against the task. List at most three concrete issues. "
        "If there are none, say so in one sentence."
    ),
    "evaluator": (
        "Summarize what the automatic checks established and which review concerns remain. "
        "Use the recorded result without changing it. Write at most three short sentences."
    ),
    "memory": (
        "Write one short reusable lesson for similar tasks. Exclude the original brief, "
        "private details, and verbatim deliverable content."
    ),
}


def check_artifact(artifact, requirements):
    checks = [{"check": "nonempty", "passed": bool(artifact.strip())}]
    checks.extend({"check": "contains", "literal": literal, "passed": literal in artifact}
                  for literal in requirements)
    return {"passed": all(check["passed"] for check in checks), "checks": checks}


def run_stage(store, backend, job):
    role = ROLES[job["stage"]]
    completed = {item["role"]: item["output"] for item in store.checkpoints(job["id"])}
    requirements = json.loads(job["requirements"])
    if role == "tester":
        started = time.monotonic()
        output = check_artifact(completed["developer"], requirements)
        metrics = {"backend": "deterministic", "seconds": round(time.monotonic() - started, 3)}
        return role, output, metrics, None, None

    inputs = {"task": job["task"], "required_literals": requirements}
    inputs.update({field: completed[field] for field in CONTEXT_FIELDS[role]})
    if role == "researcher":
        inputs["previous_notes"] = [entry["note"] for entry in store.notes(job["scope"])]

    if role == "memory" and (not job["scope"] or not completed["tester"]["passed"]):
        output = {"saved": False}
        metrics = {"backend": "deterministic", "seconds": 0}
    else:
        output, metrics = backend.generate(role, PROMPTS[role], inputs)
    if role == "memory":
        state = "succeeded" if completed["tester"]["passed"] else "rejected"
        note = output[:512] if isinstance(output, str) else None
        return role, output, metrics, state, note
    return role, output, metrics, None, None


def work(store, backend, *, watch=False, retry_delay=2, poll=1, report=lambda _: None):
    """Process ready stages, or poll for delayed and newly submitted work."""
    with store.worker_lock():
        store.recover()
        while True:
            job = store.claim()
            if job is None:
                if not watch:
                    return
                time.sleep(poll)
                continue
            try:
                result = run_stage(store, backend, job)
            except InferenceError as exc:
                delay = min(60, retry_delay * 2 ** (job["attempts"] - 1))
                store.fail_attempt(job, str(exc), delay)
                report(f'{job["id"]} {ROLES[job["stage"]]} attempt {job["attempts"]}: {exc}')
            else:
                store.complete(job, *result)
                report(f'{job["id"]} {result[0]} {result[3] or "checkpointed"}')
