"""Experimental task lifecycle. Production execution remains disabled pending isolation."""
import asyncio
import json
import time
import re
import uuid
from pathlib import Path

from delegraft.core import AgentEvent, ExecutionRequest, State
from delegraft.ownership import OwnerLock
from delegraft.storage import Store
from delegraft.workspace import Workspace, changes, create_workspace
from delegraft.verification import verify


class TaskManager:
    def __init__(self, state_dir: Path, adapter, *, execution_allowed: bool = False):
        state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = OwnerLock(state_dir / 'owner.lock')
        self.lock.acquire()
        try:
            self.store = Store(state_dir / 'tasks.sqlite3')
            self.store.connection.execute("CREATE TABLE IF NOT EXISTS task_details (task_id TEXT PRIMARY KEY REFERENCES tasks(id), workspace TEXT, base TEXT, verification_exit INTEGER, verification_timed_out INTEGER, review TEXT)")
            columns = {row[1] for row in self.store.connection.execute('PRAGMA table_info(task_details)')}
            if 'session_id' not in columns:
                self.store.connection.execute('ALTER TABLE task_details ADD COLUMN session_id TEXT')
            for name, kind in (('model', 'TEXT'), ('usage', 'TEXT'), ('duration', 'REAL')):
                if name not in columns:
                    self.store.connection.execute(f'ALTER TABLE task_details ADD COLUMN {name} {kind}')
            self.store.recover()
        except BaseException:
            self.lock.close()
            raise
        self.adapter = adapter
        self.execution_allowed = execution_allowed
        self.running: dict[str, asyncio.Task] = {}

    def submit(self, repo: Path, root: Path, prompt: str, model: str) -> str:
        if not self.execution_allowed:
            raise PermissionError('Worker execution disabled: isolation is not verified')
        if self.running:
            raise ValueError('Only one task may run at a time')
        if not prompt or len(prompt) > 16000:
            raise ValueError('Invalid prompt size')
        task_id = uuid.uuid4().hex
        self.store.create(task_id)
        self.store.move(task_id, State.CREATED, State.QUEUED)
        self.running[task_id] = asyncio.create_task(self._run(task_id, repo, root, prompt, model))
        return task_id

    async def _run(self, task_id: str, repo: Path, root: Path, prompt: str, model: str):
        started = time.monotonic()
        try:
            self.store.move(task_id, State.QUEUED, State.RUNNING)
            workspace = await asyncio.to_thread(create_workspace, repo, root)
            self.store.connection.execute('INSERT INTO task_details(task_id,workspace,base,model) VALUES (?,?,?,?)', (task_id, str(workspace.path), workspace.base_commit, model))
            request = ExecutionRequest(task_id, uuid.uuid4().hex, prompt, workspace.path, model)
            async for event in self.adapter.run(request):
                # Preserve only an allowlisted event type, not untrusted raw event content.
                kind = event.kind if event.kind in {'step_start', 'step_finish', 'text'} else 'other'
                session_id = event.raw.get('sessionID')
                if isinstance(session_id, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', session_id):
                    self.store.connection.execute('UPDATE task_details SET session_id=? WHERE task_id=?', (session_id, task_id))
                part = event.raw.get('part')
                if kind == 'step_finish' and isinstance(part, dict):
                    tokens = part.get('tokens')
                    usage = {}
                    if isinstance(tokens, dict):
                        for key in ('input', 'output', 'reasoning'):
                            value = tokens.get(key)
                            if type(value) is int and value >= 0:
                                usage[key] = value
                        cache = tokens.get('cache')
                        if isinstance(cache, dict):
                            usage['cache'] = {key: cache[key] for key in ('read', 'write') if type(cache.get(key)) is int and cache[key] >= 0}
                    cost = part.get('cost')
                    if type(cost) in (int, float) and 0 <= cost < 1e12:
                        usage['reported_cost'] = cost
                    self.store.connection.execute('UPDATE task_details SET usage=? WHERE task_id=?', (json.dumps(usage), task_id))
                safe = AgentEvent(kind, {'type': kind})
                self.store.append(task_id, uuid.uuid4().hex, safe)
            self.store.move(task_id, State.RUNNING, State.VERIFICATION_PENDING)
        except asyncio.CancelledError:
            current = self.store.state(task_id)
            if current in {State.QUEUED, State.RUNNING}:
                self.store.move(task_id, current, State.CANCELLED)
            raise
        except TimeoutError:
            if self.store.state(task_id) == State.RUNNING:
                self.store.move(task_id, State.RUNNING, State.TIMED_OUT)
        except Exception:
            current = self.store.state(task_id)
            if current == State.RUNNING:
                self.store.move(task_id, current, State.FAILED)
        finally:
            self.store.connection.execute('UPDATE task_details SET duration=? WHERE task_id=?', (time.monotonic() - started, task_id))
            self.running.pop(task_id, None)

    def result(self, task_id: str) -> dict:
        state = self.store.state(task_id)
        row = self.store.connection.execute('SELECT verification_exit, verification_timed_out, review, session_id, model, usage, duration FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        return {'task_id': task_id, 'state': state.value, 'verification_exit': row[0] if row else None,
                'verification_timed_out': bool(row[1]) if row and row[1] is not None else None,
                'review': row[2] if row else None, 'session_id': row[3] if row else None, 'model': row[4] if row else None, 'provider_usage': json.loads(row[5]) if row and row[5] else None, 'duration_seconds': row[6] if row else None}

    def diff(self, task_id: str) -> tuple[bytes, list[str]]:
        row = self.store.connection.execute('SELECT workspace,base FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        return changes(Workspace(Path(row[0]), row[1]))

    async def verify_task(self, task_id: str, trusted_command: tuple[str, ...]):
        # Only the orchestrator supplies this argument; worker events are never commands.
        row = self.store.connection.execute('SELECT workspace FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        self.store.move(task_id, State.VERIFICATION_PENDING, State.VERIFYING)
        try:
            outcome = await asyncio.to_thread(verify, Path(row[0]), trusted_command)
            self.store.connection.execute('UPDATE task_details SET verification_exit=?, verification_timed_out=? WHERE task_id=?', (outcome.exit_code, int(outcome.timed_out), task_id))
            self.store.move(task_id, State.VERIFYING, State.REVIEW_PENDING)
            return outcome
        except BaseException:
            self.store.move(task_id, State.VERIFYING, State.INTERRUPTED)
            raise

    def review(self, task_id: str, decision: str):
        if decision not in ('accept', 'reject', 'request_changes'):
            raise ValueError('Invalid review decision')
        result = self.result(task_id)
        if decision == 'accept' and (result['verification_exit'] != 0 or result['verification_timed_out'] is not False):
            raise ValueError('Acceptance requires successful independent verification')
        target = {'accept': State.ACCEPTED, 'reject': State.REJECTED, 'request_changes': State.CHANGES_REQUESTED}[decision]
        # Both decision and state are committed atomically.
        self.store.connection.execute('BEGIN IMMEDIATE')
        try:
            self.store.move(task_id, State.REVIEW_PENDING, target)
            self.store.connection.execute('UPDATE task_details SET review=? WHERE task_id=?', (decision, task_id))
            self.store.connection.execute('COMMIT')
        except BaseException:
            self.store.connection.execute('ROLLBACK')
            raise

    async def cancel(self, task_id: str):
        task = self.running.get(task_id)
        if task is None:
            raise KeyError(task_id)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        # A task cancelled before its coroutine starts cannot execute its cleanup.
        if self.store.state(task_id) == State.QUEUED:
            self.store.move(task_id, State.QUEUED, State.CANCELLED)
            self.running.pop(task_id, None)

    async def close(self):
        tasks = list(self.running.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        for task_id in list(self.running):
            if self.store.state(task_id) == State.QUEUED:
                self.store.move(task_id, State.QUEUED, State.CANCELLED)
        self.running.clear()
        self.store.close()
        self.lock.close()
