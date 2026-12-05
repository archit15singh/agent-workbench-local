import json
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from workbench.backend import CliFallback, Demo, InferenceError, ollama_content
from workbench.store import Store, WorkerBusy
from workbench.worker import ROLES, work


class RecordingModel(Demo):
    def __init__(self, broken=None):
        self.calls = []
        self.broken = broken

    def generate(self, role, prompt, inputs):
        self.calls.append((role, inputs))
        if role == self.broken:
            raise InferenceError("temporary error")
        return super().generate(role, prompt, inputs)


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "jobs.sqlite3"
        self.store = Store(self.path)
        self.addCleanup(self.store.close)

    def submit(self, priority=0, required=("restoring",), scope=None, attempts=2):
        return self.store.enqueue("Make a backup runbook", priority, required, scope, attempts)

    def test_priority_and_independent_memory_scopes(self):
        later = self.submit(scope="different")
        earlier = self.submit(priority=10, scope="home")
        model = RecordingModel()
        reports = []
        work(self.store, model, report=reports.append)

        self.assertTrue(reports[0].startswith(f"{earlier} researcher "))
        self.assertEqual(self.store.show(later)["state"], "succeeded")
        self.assertEqual([step["role"] for step in self.store.checkpoints(earlier)], list(ROLES))
        self.assertEqual(self.store.notes("home")[0]["job_id"], earlier)

        followup = self.submit(scope="home")
        work(self.store, model)
        researcher, developer = model.calls[-5:-3]
        self.assertEqual(researcher[1]["previous_notes"], [Demo.RESPONSES["memory"]])
        self.assertNotIn("previous_notes", developer[1])
        self.assertEqual(self.store.show(followup)["state"], "succeeded")

    def test_rejection_has_check_evidence_and_writes_no_memory(self):
        job = self.submit(required=("missing literal",), scope="home")
        model = RecordingModel()
        work(self.store, model)
        result = self.store.show(job)
        self.assertEqual(result["state"], "rejected")
        self.assertFalse(result["checkpoints"][3]["output"]["passed"])
        self.assertEqual(self.store.notes("home"), [])
        self.assertNotIn("memory", [role for role, _ in model.calls])

    def test_retry_exhaustion_and_manual_resume(self):
        job = self.submit(scope="home")
        model = RecordingModel("developer")
        work(self.store, model, retry_delay=0)
        failed = self.store.show(job)
        self.assertEqual((failed["state"], failed["stage"], failed["attempts"]), ("failed", 1, 2))
        self.assertEqual([role for role, _ in model.calls], ["researcher", "developer", "developer"])

        with closing(Store(self.path)) as reopened:
            self.assertTrue(reopened.requeue(job))
            recovered = RecordingModel()
            work(reopened, recovered)
            self.assertEqual(recovered.calls[0][0], "developer")
            self.assertEqual(reopened.show(job)["state"], "succeeded")

    def test_dead_worker_releases_lock_and_resumes_from_checkpoint(self):
        job = self.submit()
        script = """
import os
import sys
from pathlib import Path
from workbench.store import Store

store = Store(Path(sys.argv[1]))
with store.worker_lock():
    first = store.claim()
    store.complete(first, "researcher", "Already checkpointed", {})
    store.claim()
    os._exit(23)
"""
        process = subprocess.run([sys.executable, "-c", script, str(self.path)], check=False)
        self.assertEqual(process.returncode, 23)
        self.assertEqual(self.store.show(job)["state"], "running")
        recovered = RecordingModel()
        work(self.store, recovered)
        self.assertEqual(recovered.calls[0][0], "developer")
        self.assertEqual(recovered.calls[0][1]["researcher"], "Already checkpointed")
        self.assertEqual(self.store.show(job)["state"], "succeeded")

    def test_database_excludes_a_second_worker(self):
        with self.store.worker_lock(), closing(Store(self.path)) as second:
            with self.assertRaises(WorkerBusy):
                work(second, Demo())

    def test_fallback_passes_role_and_inputs_as_data(self):
        primary = RecordingModel("developer")
        adapter = [sys.executable, "-c",
                   'import json, sys; print(json.load(sys.stdin)["inputs"]["task"])']
        backend = CliFallback(primary, adapter, 10)
        text, metrics = backend.generate("developer", "Deliver", {"task": "A literal task"})
        self.assertEqual(text, "A literal task")
        self.assertEqual(metrics["backend"], "cli-fallback")
        self.assertEqual(metrics["primary_error"], "temporary error")

    def test_base_qwen_template_reasoning_is_not_part_of_the_answer(self):
        message = {"content": "Draft reasoning.\n</think>\nVerify by restoring one file."}
        self.assertEqual(ollama_content("qwen3:4b", message), "Verify by restoring one file.")
        self.assertEqual(ollama_content("qwen3:4b-instruct", message), message["content"])

    def test_cli_runs_pipeline_against_ollama_protocol(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, body))
                reason = "length" if len(requests) == 1 else "stop"
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({
                    "message": {"content": "Verify by restoring one file."},
                    "done": True,
                    "done_reason": reason, "prompt_eval_count": 12, "eval_count": 7,
                }).encode())

            def log_message(self, *_):
                pass

        def cli(*args):
            return subprocess.run(
                [sys.executable, "-m", "workbench", "--db", str(self.path), *args],
                check=True, capture_output=True, text=True, timeout=10,
            ).stdout.strip()

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                job = cli("submit", "--task", "Backup notes", "--require", "restoring", "--scope", "home")
                cli("work", "--url", f"http://127.0.0.1:{server.server_port}", "--retry-delay", "0")
                self.assertEqual(cli("artifact", job), "Verify by restoring one file.")
                self.assertEqual(json.loads(cli("show", job))["state"], "succeeded")
            finally:
                server.shutdown()
                thread.join()

        self.assertEqual(len(requests), 6)
        self.assertEqual(requests[0], requests[1])
        self.assertTrue(all(path == "/api/chat" for path, _ in requests))
        self.assertEqual({body["model"] for _, body in requests}, {"qwen3:4b-instruct"})
        self.assertEqual({body["options"]["num_ctx"] for _, body in requests}, {4096})
        self.assertEqual({body["options"]["num_predict"] for _, body in requests}, {1024})
        self.assertEqual(len({body["messages"][0]["content"] for _, body in requests}), 5)
        self.assertTrue(all(len(body["messages"]) == 2 for _, body in requests))
        for (_, body), role in zip(requests, ("researcher", "researcher", "developer",
                                              "reviewer", "evaluator", "memory"), strict=True):
            self.assertIn(f"Your role is {role}.", body["messages"][1]["content"])


if __name__ == "__main__":
    unittest.main()
