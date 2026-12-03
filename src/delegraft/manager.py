"""Experimental task lifecycle. Production execution remains disabled pending isolation."""
import asyncio
import uuid
from pathlib import Path

from delegraft.core import AgentEvent, ExecutionRequest, State
from delegraft.ownership import OwnerLock
from delegraft.storage import Store
from delegraft.workspace import create_workspace


class TaskManager:
    def __init__(self, state_dir: Path, adapter, *, execution_allowed: bool = False):
        state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = OwnerLock(state_dir / 'owner.lock')
        self.lock.acquire()
        try:
            self.store = Store(state_dir / 'tasks.sqlite3')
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
        if not prompt or len(prompt) > 16000:
            raise ValueError('Invalid prompt size')
        task_id = uuid.uuid4().hex
        self.store.create(task_id)
        self.store.move(task_id, State.CREATED, State.QUEUED)
        self.running[task_id] = asyncio.create_task(self._run(task_id, repo, root, prompt, model))
        return task_id

    async def _run(self, task_id: str, repo: Path, root: Path, prompt: str, model: str):
        try:
            self.store.move(task_id, State.QUEUED, State.RUNNING)
            workspace = await asyncio.to_thread(create_workspace, repo, root)
            request = ExecutionRequest(task_id, uuid.uuid4().hex, prompt, workspace.path, model)
            async for event in self.adapter.run(request):
                # Preserve only an allowlisted event type, not untrusted raw event content.
                kind = event.kind if event.kind in {'step_start', 'step_finish', 'text'} else 'other'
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
            self.running.pop(task_id, None)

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
