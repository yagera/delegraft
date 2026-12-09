"""Experimental task lifecycle. Production execution remains disabled pending isolation."""
import asyncio
import hashlib
import json
import time
import re
import uuid
from pathlib import Path

from delegraft.cgroups import recover_leases
from delegraft.core import AgentEvent, ExecutionRequest, ProviderRateLimited, State
from delegraft.ownership import OwnerLock
from delegraft.profiles import ExecutionProfile, require_execution
from delegraft.storage import Store
from delegraft.workspace import Workspace, changes, create_workspace, remove_workspace
from delegraft.verification import verify, verify_blackbox
from delegraft.usage import record_step, summary
from delegraft.security import require_no_known_secrets
from delegraft.state import prepare_database, prepare_state_directory, secure_state_files


class TaskManager:
    def __init__(self, state_dir: Path, adapter, *, execution_allowed: bool = False,
                 profile: ExecutionProfile | None = None, project_allowed: bool = False,
                 backend_verified: bool = False, native_consent: bool = False,
                 client_policy_verified: bool = False, trusted_local_consent: bool = False,
                 max_repair_rounds: int = 3):
        if profile is None:
            # Compatibility for callers that still pass only the legacy boolean.
            # Production callers select an explicit profile and policy context.
            if execution_allowed:
                profile = ExecutionProfile.TRUSTED_LOCAL
                project_allowed = True
                trusted_local_consent = True
            else:
                profile = ExecutionProfile.OBSERVE
        if type(max_repair_rounds) is not int or not 0 <= max_repair_rounds <= 10:
            raise ValueError('max_repair_rounds must be between 0 and 10')
        self.profile = profile
        self.project_allowed = project_allowed
        self.backend_verified = backend_verified
        self.native_consent = native_consent
        self.client_policy_verified = client_policy_verified
        self.trusted_local_consent = trusted_local_consent
        self.max_repair_rounds = max_repair_rounds
        self.state_dir = prepare_state_directory(state_dir)
        self.lock = OwnerLock(self.state_dir / 'owner.lock')
        self.lock.acquire()
        try:
            recover_leases(self.state_dir)
            database = prepare_database(self.state_dir)
            self.store = Store(database)
            self.store.connection.execute("CREATE TABLE IF NOT EXISTS task_details (task_id TEXT PRIMARY KEY REFERENCES tasks(id), workspace TEXT, base TEXT, verification_exit INTEGER, verification_timed_out INTEGER, review TEXT)")
            columns = {row[1] for row in self.store.connection.execute('PRAGMA table_info(task_details)')}
            if 'session_id' not in columns:
                self.store.connection.execute('ALTER TABLE task_details ADD COLUMN session_id TEXT')
            for name, kind in (('model', 'TEXT'), ('usage', 'TEXT'), ('duration', 'REAL'), ('repair_rounds', 'INTEGER NOT NULL DEFAULT 0'), ('verification_duration', 'REAL'), ('failure_kind', 'TEXT'), ('rate_retries', 'INTEGER NOT NULL DEFAULT 0'), ('verified_digest', 'TEXT'), ('accepted_digest', 'TEXT')):
                if name not in columns:
                    self.store.connection.execute(f'ALTER TABLE task_details ADD COLUMN {name} {kind}')
            self.store.connection.execute('CREATE TABLE IF NOT EXISTS usage_steps (task_id TEXT NOT NULL, attempt_id TEXT NOT NULL, event_key TEXT NOT NULL, identified INTEGER NOT NULL, usage TEXT NOT NULL, UNIQUE(task_id, event_key))')
            self.store.connection.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, task_id TEXT NOT NULL, duration REAL)')
            self.store.recover()
            secure_state_files(self.state_dir)
        except BaseException:
            if hasattr(self, 'store'):
                self.store.close()
            self.lock.close()
            raise
        self.adapter = adapter
        self.execution_allowed = self._policy_allows_execution()
        self.running: dict[str, asyncio.Task] = {}
        self.pending_approvals: dict[str, dict] = {}

    def _policy_allows_execution(self) -> bool:
        try:
            self._require_execution()
        except PermissionError:
            return False
        return True

    def _require_execution(self) -> None:
        require_execution(
            self.profile,
            backend_verified=self.backend_verified,
            project_allowed=self.project_allowed,
            native_consent=self.native_consent,
            client_policy_verified=self.client_policy_verified,
            trusted_local_consent=self.trusted_local_consent,
        )

    def submit(self, repo: Path, root: Path, prompt: str, model: str) -> str:
        self._require_execution()
        if self.running:
            raise ValueError('Only one task may run at a time')
        if not prompt or len(prompt) > 16000:
            raise ValueError('Invalid prompt size')
        task_id = uuid.uuid4().hex
        self.store.create(task_id)
        self.store.move(task_id, State.CREATED, State.QUEUED)
        self.running[task_id] = asyncio.create_task(self._run(task_id, repo, root, prompt, model))
        return task_id

    async def _run(self, task_id: str, repo: Path, root: Path, prompt: str, model: str,
                   existing_workspace: Workspace | None = None, session_id: str | None = None):
        started = time.monotonic()
        attempt_id = uuid.uuid4().hex
        self.store.connection.execute('INSERT INTO attempts(id,task_id) VALUES (?,?)', (attempt_id, task_id))
        try:
            self.store.move(task_id, State.QUEUED, State.RUNNING)
            if existing_workspace is None:
                creation = asyncio.create_task(asyncio.to_thread(create_workspace, repo, root))
                try:
                    workspace = await asyncio.shield(creation)
                except asyncio.CancelledError:
                    # Wait for Git to finish so a created worktree is not lost on cancellation.
                    try:
                        workspace = await creation
                        self.store.connection.execute('INSERT INTO task_details(task_id,workspace,base,model) VALUES (?,?,?,?)', (task_id, str(workspace.path), workspace.base_commit, model))
                    except Exception:
                        pass
                    raise
                self.store.connection.execute('INSERT INTO task_details(task_id,workspace,base,model) VALUES (?,?,?,?)', (task_id, str(workspace.path), workspace.base_commit, model))
            else:
                workspace = existing_workspace
            request = ExecutionRequest(task_id, attempt_id, prompt, workspace.path, model, session_id)
            async for event in self.adapter.run(request):
                # Preserve only an allowlisted event type, not untrusted raw event content.
                kind = event.kind if event.kind in {'step_start', 'step_finish', 'text', 'tool_use', 'permission_request'} else 'other'
                if kind == 'permission_request':
                    if task_id in self.pending_approvals:
                        raise ValueError('Concurrent approvals are unsupported')
                    encoded = json.dumps(event.raw, ensure_ascii=True).encode()
                    if len(encoded) > 32768:
                        raise ValueError('Approval request exceeds size limit')
                    require_no_known_secrets(encoded)
                    self.pending_approvals[task_id] = event.raw
                    self.store.move(task_id, State.RUNNING, State.WAITING_FOR_APPROVAL)
                session_id = event.raw.get('sessionID')
                if isinstance(session_id, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', session_id):
                    self.store.connection.execute('UPDATE task_details SET session_id=? WHERE task_id=?', (session_id, task_id))
                part = event.raw.get('part')
                if kind == 'step_finish' and isinstance(part, dict):
                    record_step(self.store.connection, task_id, attempt_id, part)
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
            if self.store.state(task_id) != State.RUNNING:
                raise ValueError('Worker completed while approval was pending')
            self.store.move(task_id, State.RUNNING, State.VERIFICATION_PENDING)
        except asyncio.CancelledError:
            current = self.store.state(task_id)
            if current in {State.QUEUED, State.RUNNING, State.WAITING_FOR_APPROVAL}:
                self.store.move(task_id, current, State.CANCELLED)
            raise
        except ProviderRateLimited:
            self.store.connection.execute('UPDATE task_details SET failure_kind=? WHERE task_id=?', ('rate_limited', task_id))
            current = self.store.state(task_id)
            if current in {State.RUNNING, State.WAITING_FOR_APPROVAL}:
                self.store.move(task_id, current, State.FAILED)
        except TimeoutError:
            current = self.store.state(task_id)
            if current in {State.RUNNING, State.WAITING_FOR_APPROVAL}:
                self.store.move(task_id, current, State.TIMED_OUT)
        except Exception:
            current = self.store.state(task_id)
            if current in {State.RUNNING, State.WAITING_FOR_APPROVAL}:
                self.store.move(task_id, current, State.FAILED)
        finally:
            duration = time.monotonic() - started
            self.store.connection.execute('UPDATE attempts SET duration=? WHERE id=?', (duration, attempt_id))
            self.store.connection.execute('UPDATE task_details SET duration=? WHERE task_id=?', (duration, task_id))
            self.running.pop(task_id, None)
            self.pending_approvals.pop(task_id, None)

    def approval(self, task_id: str) -> dict:
        if self.store.state(task_id) != State.WAITING_FOR_APPROVAL or task_id not in self.pending_approvals:
            raise ValueError('No pending approval')
        return self.pending_approvals[task_id]

    async def resolve_approval(self, task_id: str, request_id: str | int, option_id: str):
        approval = self.approval(task_id)
        expected = approval.get('request_id')
        if type(request_id) is not type(expected) or request_id != expected:
            raise ValueError('Approval request no longer matches')
        options = approval.get('options')
        if not isinstance(options, list) or not any(isinstance(item, dict) and item.get('optionId') == option_id and item.get('kind') in ('allow_once', 'reject_once') for item in options):
            raise ValueError('Only a displayed allow-once or reject-once option can be selected')
        responder = getattr(self.adapter, 'respond_permission', None)
        if responder is None:
            raise ValueError('Adapter does not support approval responses')
        self.pending_approvals.pop(task_id, None)
        self.store.move(task_id, State.WAITING_FOR_APPROVAL, State.RUNNING)
        try:
            await responder(task_id, approval['request_id'], option_id)
        except BaseException:
            if self.store.state(task_id) == State.RUNNING:
                self.pending_approvals[task_id] = approval
                self.store.move(task_id, State.RUNNING, State.WAITING_FOR_APPROVAL)
            raise

    def result(self, task_id: str) -> dict:
        state = self.store.state(task_id)
        row = self.store.connection.execute('SELECT verification_exit, verification_timed_out, review, session_id, model, usage, duration, verification_duration, failure_kind FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        usage = summary(self.store.connection, task_id)
        return {'task_id': task_id, 'state': state.value, 'verification_exit': row[0] if row else None,
                'verification_timed_out': bool(row[1]) if row and row[1] is not None else None,
                'review': row[2] if row else None, 'session_id': row[3] if row else None, 'model': row[4] if row else None,
                'provider_usage_last_step': json.loads(row[5]) if row and row[5] else None,
                'provider_usage_aggregate': usage['aggregate'],
                'provider_usage_unknown': usage['unknown'],
                'duration_seconds': row[6] if row else None, 'verification_duration_seconds': row[7] if row else None,
                'failure_kind': row[8] if row else None,
                'attempt_count': self.store.connection.execute('SELECT count(*) FROM attempts WHERE task_id=?', (task_id,)).fetchone()[0] or None,
                'usage_observation': usage,
                'observed_tool_events': self.store.connection.execute("SELECT count(*) FROM events WHERE task_id=? AND kind='tool_use'", (task_id,)).fetchone()[0] or None,
                'total_attempt_duration_seconds': self.store.connection.execute('SELECT CASE WHEN count(*)=count(duration) THEN sum(duration) ELSE NULL END FROM attempts WHERE task_id=?', (task_id,)).fetchone()[0]}

    def diff(self, task_id: str) -> tuple[bytes, list[str]]:
        row = self.store.connection.execute('SELECT workspace,base FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        patch, files = changes(Workspace(Path(row[0]), row[1]))
        require_no_known_secrets(patch)
        return patch, files

    async def verify_task(self, task_id: str, trusted_command: tuple[str, ...], *, blackbox=None):
        # Only the orchestrator supplies this argument; worker events are never commands.
        row = self.store.connection.execute('SELECT workspace FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        self.store.move(task_id, State.VERIFICATION_PENDING, State.VERIFYING)
        try:
            before = hashlib.sha256(self.diff(task_id)[0]).hexdigest()
            if blackbox is None:
                operation = asyncio.to_thread(verify, Path(row[0]), trusted_command)
            else:
                program, cases = blackbox
                operation = asyncio.to_thread(
                    verify_blackbox, Path(row[0]), program, cases, state_dir=self.state_dir
                )
            verification = asyncio.create_task(operation)
            try:
                outcome = await asyncio.shield(verification)
            except asyncio.CancelledError:
                # Thread-backed verification cannot be stopped by cancelling its awaiter.
                try:
                    await verification
                except Exception:
                    pass
                raise
            after = hashlib.sha256(self.diff(task_id)[0]).hexdigest()
            if before != after:
                raise ValueError('Workspace changed during verification')
            self.store.connection.execute('UPDATE task_details SET verification_exit=?, verification_timed_out=?, verification_duration=?, verified_digest=? WHERE task_id=?', (outcome.exit_code, int(outcome.timed_out), outcome.duration_seconds, after, task_id))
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
        accepted_digest = None
        if decision == 'accept':
            accepted_digest = hashlib.sha256(self.diff(task_id)[0]).hexdigest()
            verified = self.store.connection.execute('SELECT verified_digest FROM task_details WHERE task_id=?', (task_id,)).fetchone()
            if not verified or verified[0] != accepted_digest:
                raise ValueError('Workspace differs from the verified result')
        target = {'accept': State.ACCEPTED, 'reject': State.REJECTED, 'request_changes': State.CHANGES_REQUESTED}[decision]
        # Both decision and state are committed atomically.
        self.store.connection.execute('BEGIN IMMEDIATE')
        try:
            self.store.move(task_id, State.REVIEW_PENDING, target)
            self.store.connection.execute('UPDATE task_details SET review=?, accepted_digest=? WHERE task_id=?', (decision, accepted_digest, task_id))
            self.store.connection.execute('COMMIT')
        except BaseException:
            self.store.connection.execute('ROLLBACK')
            raise

    def continue_task(self, task_id: str, feedback: str, max_rounds: int | None = None):
        self._require_execution()
        if max_rounds is None:
            max_rounds = self.max_repair_rounds
        if self.running:
            raise ValueError('Only one task may run at a time')
        if not feedback or len(feedback) > 16000:
            raise ValueError('Invalid feedback')
        if not self.adapter.capabilities().continuation:
            raise ValueError('Adapter does not support session continuation')
        row = self.store.connection.execute(
            'SELECT workspace,base,model,session_id,repair_rounds FROM task_details WHERE task_id=?',
            (task_id,)).fetchone()
        if row is None or not row[3]:
            raise ValueError('No resumable worker session')
        if row[4] >= max_rounds:
            raise ValueError('Repair round limit reached')
        workspace = Workspace(Path(row[0]), row[1])
        if not workspace.path.is_dir():
            raise ValueError('Workspace is unavailable')
        self.store.connection.execute('BEGIN IMMEDIATE')
        try:
            self.store.move(task_id, State.CHANGES_REQUESTED, State.QUEUED)
            self.store.connection.execute(
                'UPDATE task_details SET repair_rounds=repair_rounds+1, verification_exit=NULL, verification_timed_out=NULL, verification_duration=NULL, verified_digest=NULL, accepted_digest=NULL, review=NULL WHERE task_id=?', (task_id,))
            self.store.connection.execute('COMMIT')
        except BaseException:
            self.store.connection.execute('ROLLBACK')
            raise
        self.running[task_id] = asyncio.create_task(
            self._run(task_id, workspace.path, workspace.path, feedback, row[2], workspace, row[3]))

    def retry_rate_limit(self, task_id: str, instruction: str):
        """Explicitly retry one rate-limited session with the same model; never automatic."""
        try:
            self._require_execution()
        except PermissionError as exc:
            raise ValueError('Execution disabled or another task is running') from exc
        if self.running:
            raise ValueError('Execution disabled or another task is running')
        if not instruction or len(instruction) > 16000 or not self.adapter.capabilities().continuation:
            raise ValueError('A continuation instruction and capability are required')
        row = self.store.connection.execute('SELECT workspace,base,model,session_id,failure_kind,rate_retries FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        if row is None or row[4] != 'rate_limited' or not row[3] or row[5] >= 1:
            raise ValueError('No retryable session or retry limit reached')
        workspace = Workspace(Path(row[0]), row[1])
        if not workspace.path.is_dir():
            raise ValueError('Workspace is unavailable')
        self.store.connection.execute('BEGIN IMMEDIATE')
        try:
            self.store.move(task_id, State.FAILED, State.QUEUED)
            self.store.connection.execute('UPDATE task_details SET rate_retries=rate_retries+1,failure_kind=NULL WHERE task_id=?', (task_id,))
            self.store.connection.execute('COMMIT')
        except BaseException:
            self.store.connection.execute('ROLLBACK')
            raise
        self.running[task_id] = asyncio.create_task(self._run(task_id, workspace.path, workspace.path, instruction, row[2], workspace, row[3]))

    def cleanup(self, task_id: str, repo: Path, root: Path):
        if self.store.state(task_id) not in {State.ACCEPTED, State.REJECTED, State.FAILED, State.CANCELLED, State.TIMED_OUT}:
            raise ValueError('Task is not terminal')
        row = self.store.connection.execute('SELECT workspace,base FROM task_details WHERE task_id=?', (task_id,)).fetchone()
        if row is None:
            raise ValueError('No workspace')
        remove_workspace(repo, root, Workspace(Path(row[0]), row[1]))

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
