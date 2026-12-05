"""SQLite job queue and stage checkpoints."""

import fcntl
import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    task TEXT NOT NULL,
    priority INTEGER NOT NULL,
    requirements TEXT NOT NULL,
    scope TEXT,
    state TEXT NOT NULL DEFAULT 'queued'
        CHECK (state IN ('queued', 'running', 'succeeded', 'rejected', 'failed')),
    stage INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL,
    ready_at REAL NOT NULL,
    created_at REAL NOT NULL,
    ended_at REAL,
    error TEXT
);
CREATE INDEX IF NOT EXISTS ready_jobs ON jobs (state, priority DESC, id, ready_at);
CREATE TABLE IF NOT EXISTS checkpoints (
    job_id INTEGER NOT NULL REFERENCES jobs (id),
    stage INTEGER NOT NULL,
    role TEXT NOT NULL,
    output TEXT NOT NULL,
    metrics TEXT NOT NULL,
    PRIMARY KEY (job_id, stage)
);
CREATE TABLE IF NOT EXISTS memory (
    job_id INTEGER PRIMARY KEY REFERENCES jobs (id),
    scope TEXT NOT NULL,
    note TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS memory_scope ON memory (scope, job_id DESC);
"""


class WorkerBusy(Exception):
    pass


class Store:
    def __init__(self, path):
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    @contextmanager
    def worker_lock(self) -> Iterator[None]:
        # Keep the lockfile inode stable. The kernel drops the lock on process exit.
        with self.path.with_suffix(self.path.suffix + ".worker.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise WorkerBusy("a worker already owns this database") from exc
            yield

    def enqueue(self, task, priority, requirements, scope, max_attempts):
        now = time.time()
        with self.db:
            return self.db.execute(
                """INSERT INTO jobs (task, priority, requirements, scope,
                                     max_attempts, ready_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (task, priority, json.dumps(requirements), scope, max_attempts, now, now),
            ).lastrowid

    def recover(self):
        """Call under the worker lock, after a previous worker has exited."""
        for job in self.db.execute("SELECT * FROM jobs WHERE state = 'running'").fetchall():
            self.fail_attempt(job, "worker stopped before the stage was checkpointed", 0)

    def claim(self):
        with self.db:
            return self.db.execute(
                """UPDATE jobs SET state = 'running', attempts = attempts + 1
                   WHERE id = (
                       SELECT id FROM jobs WHERE state = 'queued' AND ready_at <= ?
                       ORDER BY priority DESC, id LIMIT 1
                   )
                   RETURNING *""",
                (time.time(),),
            ).fetchone()

    def complete(self, job, role, output, metrics, terminal=None, note=None):
        now = time.time()
        with self.db:
            self.db.execute(
                "INSERT INTO checkpoints VALUES (?, ?, ?, ?, ?)",
                (job["id"], job["stage"], role, json.dumps(output), json.dumps(metrics)),
            )
            self.db.execute(
                """UPDATE jobs SET stage = stage + 1, state = ?, attempts = 0,
                                   ready_at = ?, ended_at = ?, error = NULL WHERE id = ?""",
                (terminal or "queued", now, now if terminal else None, job["id"]),
            )
            if note and job["scope"]:
                self.db.execute(
                    "INSERT INTO memory VALUES (?, ?, ?)",
                    (job["id"], job["scope"], note),
                )

    def fail_attempt(self, job, error, delay):
        now = time.time()
        exhausted = job["attempts"] >= job["max_attempts"]
        with self.db:
            self.db.execute(
                """UPDATE jobs SET state = ?, ready_at = ?, ended_at = ?, error = ?
                   WHERE id = ?""",
                ("failed" if exhausted else "queued", now + delay,
                 now if exhausted else None, error, job["id"]),
            )

    def checkpoints(self, job_id):
        return [
            {"role": row["role"], "output": json.loads(row["output"]),
             "metrics": json.loads(row["metrics"])}
            for row in self.db.execute(
                "SELECT * FROM checkpoints WHERE job_id = ? ORDER BY stage", (job_id,)
            )
        ]

    def notes(self, scope, limit=5):
        if scope is None:
            return []
        return [
            dict(row) for row in self.db.execute(
                "SELECT job_id, note FROM memory WHERE scope = ? ORDER BY job_id DESC LIMIT ?",
                (scope, limit),
            )
        ]

    def list_jobs(self):
        return [dict(row) for row in self.db.execute(
            "SELECT id, state, stage, priority, attempts, ready_at, error FROM jobs ORDER BY id"
        )]

    def show(self, job_id):
        row = self.db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise ValueError(f"unknown job {job_id}")
        job = dict(row)
        job["requirements"] = json.loads(job["requirements"])
        job["checkpoints"] = self.checkpoints(job_id)
        if job["ended_at"] is not None:
            job["elapsed_seconds"] = round(job["ended_at"] - job["created_at"], 3)
        return job

    def requeue(self, job_id):
        with self.db:
            return bool(self.db.execute(
                """UPDATE jobs SET state = 'queued', attempts = 0, ready_at = ?,
                                   ended_at = NULL, error = NULL
                   WHERE id = ? AND state = 'failed'""",
                (time.time(), job_id),
            ).rowcount)
