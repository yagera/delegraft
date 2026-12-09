"""Transactional local task and event storage."""

import hashlib
import json
import sqlite3
from pathlib import Path

from delegraft.core import AgentEvent, State, transition


class Store:
    def __init__(self, path: Path):
        self.connection = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, state TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL REFERENCES tasks(id),
                event_key TEXT NOT NULL,
                kind TEXT NOT NULL,
                raw TEXT NOT NULL,
                UNIQUE(task_id, event_key)
            );
        """)

    def close(self):
        self.connection.close()

    def create(self, task_id: str):
        self.connection.execute(
            "INSERT INTO tasks VALUES (?, ?)", (task_id, State.CREATED.value)
        )

    def state(self, task_id: str) -> State:
        row = self.connection.execute(
            "SELECT state FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        if row is None:
            raise KeyError(task_id)
        return State(row[0])

    def move(self, task_id: str, expected: State, target: State):
        transition(expected, target)
        cursor = self.connection.execute(
            "UPDATE tasks SET state=? WHERE id=? AND state=?",
            (target.value, task_id, expected.value),
        )
        if cursor.rowcount != 1:
            raise ValueError("Task missing or state changed concurrently")

    def append(self, task_id: str, event_key: str, event: AgentEvent) -> bool:
        # Persist only a bounded event category, never worker-controlled raw content.
        kind = (
            event.kind
            if event.kind
            in {"step_start", "step_finish", "text", "tool_use", "permission_request"}
            else "other"
        )
        payload = json.dumps({"type": kind}, separators=(",", ":"))
        key = hashlib.sha256(event_key.encode("utf-8")).hexdigest()
        # Preserve deduplication against records made before identifiers were hashed.
        if self.connection.execute(
            "SELECT 1 FROM events WHERE task_id=? AND event_key=?", (task_id, event_key)
        ).fetchone():
            return False
        cursor = self.connection.execute(
            "INSERT INTO events(task_id,event_key,kind,raw) VALUES (?,?,?,?) "
            "ON CONFLICT(task_id,event_key) DO NOTHING",
            (task_id, key, kind, payload),
        )
        return cursor.rowcount == 1

    def events(self, task_id: str, after: int = 0, limit: int = 100):
        if not 1 <= limit <= 1000 or after < 0:
            raise ValueError("Invalid pagination")
        rows = self.connection.execute(
            "SELECT sequence,kind,raw FROM events WHERE task_id=? "
            "AND sequence>? ORDER BY sequence LIMIT ?",
            (task_id, after, limit),
        )
        return [(seq, kind, json.loads(raw)) for seq, kind, raw in rows]

    def recover(self) -> int:
        # Only states representing in-flight operations are changed; no execution is replayed.
        cursor = self.connection.execute(
            "UPDATE tasks SET state=? WHERE state IN (?,?,?,?)",
            (
                State.INTERRUPTED.value,
                State.QUEUED.value,
                State.RUNNING.value,
                State.WAITING_FOR_APPROVAL.value,
                State.VERIFYING.value,
            ),
        )
        return cursor.rowcount
