import asyncio
import subprocess
import tempfile
import unittest
from pathlib import Path

from delegraft.core import AgentEvent, State
from delegraft.manager import TaskManager
from delegraft.ownership import OwnershipError


class FakeAdapter:
    def capabilities(self):
        from delegraft.core import Capabilities
        return Capabilities(continuation=True)

    async def run(self, request):
        (request.workspace / 'file').write_text('changed')
        yield AgentEvent('text', {'type': 'text', 'text': 'secret-test-value', 'sessionID': 'session-test'})
        yield AgentEvent('step_finish', {'type': 'step_finish', 'part': {'tokens': {'input': 42, 'cache': {'read': 5}}, 'cost': 0}})


class ManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_lifecycle_and_exclusive_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            (repo / 'file').write_text('original')
            git('add', 'file')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            state = root / 'state'
            manager = TaskManager(state, FakeAdapter(), execution_allowed=True)
            with self.assertRaises(OwnershipError):
                TaskManager(state, FakeAdapter())
            task_id = manager.submit(repo, root, 'fix', 'model')
            await manager.running[task_id]
            self.assertEqual(manager.store.state(task_id), State.VERIFICATION_PENDING)
            self.assertEqual(manager.result(task_id)['session_id'], 'session-test')
            self.assertEqual(manager.result(task_id)['provider_usage_last_step']['input'], 42)
            self.assertEqual(manager.result(task_id)['provider_usage_last_step']['reported_cost'], 0)
            self.assertFalse(manager.result(task_id)['usage_observation']['complete'])
            self.assertNotIn('secret-test-value', str(manager.store.events(task_id)))
            self.assertEqual((repo / 'file').read_text(), 'original')
            diff, files = manager.diff(task_id)
            self.assertIn(b'+changed', diff)
            self.assertIn('file', files)
            import sys
            outcome = await manager.verify_task(task_id, (sys.executable, '-c', 'raise SystemExit(0)'))
            self.assertEqual(outcome.exit_code, 0)
            self.assertEqual(manager.result(task_id)['state'], 'review_pending')
            manager.review(task_id, 'accept')
            self.assertEqual(manager.result(task_id)['review'], 'accept')
            with self.assertRaises(ValueError):
                manager.continue_task(task_id, 'must not rerun accepted work')
            await manager.close()
            restarted = TaskManager(state, FakeAdapter())
            self.assertEqual(restarted.store.state(task_id), State.ACCEPTED)
            await restarted.close()

    async def test_failed_verification_cannot_be_accepted(self):
        import sys
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = TaskManager(root / 'state', FakeAdapter())
            manager.store.create('failed')
            manager.store.connection.execute('INSERT INTO task_details(task_id, workspace, base) VALUES (?, ?, ?)', ('failed', str(root), 'none'))
            manager.store.move('failed', State.CREATED, State.QUEUED)
            manager.store.move('failed', State.QUEUED, State.RUNNING)
            manager.store.move('failed', State.RUNNING, State.VERIFICATION_PENDING)
            from unittest.mock import patch
            with patch.object(manager, 'diff', return_value=(b'fake patch', [])):
                await manager.verify_task('failed', (sys.executable, '-c', 'raise SystemExit(1)'))
            with self.assertRaises(ValueError):
                manager.review('failed', 'accept')
            manager.review('failed', 'reject')
            self.assertEqual(manager.result('failed')['review'], 'reject')
            await manager.close()

    async def test_repair_reuses_session_and_limits_rounds(self):
        import sys
        from delegraft.core import Capabilities
        class RepairAdapter(FakeAdapter):
            def capabilities(self):
                return Capabilities(continuation=True)
            async def run(self, request):
                self.last_session = request.session_id
                async for event in super().run(request):
                    yield event
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            (repo / 'file').write_text('original')
            git('add', 'file')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            adapter = RepairAdapter()
            manager = TaskManager(root / 'state', adapter, execution_allowed=True)
            task_id = manager.submit(repo, root, 'fix', 'model')
            await manager.running[task_id]
            for round_number in range(3):
                await manager.verify_task(task_id, (sys.executable, '-c', 'pass'))
                manager.review(task_id, 'request_changes')
                manager.continue_task(task_id, 'Please fix')
                with self.assertRaises(ValueError):
                    manager.continue_task(task_id, 'duplicate')
                await manager.running[task_id]
                self.assertEqual(adapter.last_session, 'session-test')
                self.assertIsNone(manager.result(task_id)['verification_exit'])
            await manager.verify_task(task_id, (sys.executable, '-c', 'pass'))
            manager.review(task_id, 'request_changes')
            with self.assertRaisesRegex(ValueError, 'limit'):
                manager.continue_task(task_id, 'one too many')
            await manager.close()

    async def test_execution_disabled(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = TaskManager(Path(directory), FakeAdapter())
            with self.assertRaises(PermissionError):
                manager.submit(Path(directory), Path(directory), 'fix', 'model')
            await manager.close()

    async def test_explicit_profile_is_required_for_trusted_local(self):
        from delegraft.profiles import ExecutionProfile
        with tempfile.TemporaryDirectory() as directory:
            manager = TaskManager(
                Path(directory), FakeAdapter(),
                profile=ExecutionProfile.TRUSTED_LOCAL,
                project_allowed=True,
                trusted_local_consent=False,
            )
            self.assertFalse(manager.execution_allowed)
            with self.assertRaises(PermissionError):
                manager.submit(Path(directory), Path(directory), 'fix', 'model')
            await manager.close()

    async def test_agent_config_limits_repair_rounds(self):
        from delegraft.profiles import ExecutionProfile
        with tempfile.TemporaryDirectory() as directory:
            manager = TaskManager(
                Path(directory), FakeAdapter(),
                profile=ExecutionProfile.TRUSTED_LOCAL,
                project_allowed=True,
                trusted_local_consent=True,
                max_repair_rounds=0,
            )
            self.assertTrue(manager.execution_allowed)
            self.assertEqual(manager.max_repair_rounds, 0)
            await manager.close()

    async def test_cancel_during_workspace_creation_waits_for_git(self):
        import threading
        from unittest.mock import patch
        from delegraft.workspace import Workspace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = TaskManager(root / 'state', FakeAdapter(), execution_allowed=True)
            entered, release = threading.Event(), threading.Event()
            def delayed(*_):
                entered.set()
                release.wait(5)
                return Workspace(root, 'base')
            with patch('delegraft.manager.create_workspace', side_effect=delayed):
                task_id = manager.submit(root, root, 'fix', 'model')
                for _ in range(100):
                    if entered.is_set():
                        break
                    await asyncio.sleep(.01)
                self.assertTrue(entered.is_set())
                cancellation = asyncio.create_task(manager.cancel(task_id))
                await asyncio.sleep(.05)
                self.assertFalse(cancellation.done())
                release.set()
                await asyncio.wait_for(cancellation, 3)
                self.assertEqual(manager.store.state(task_id), State.CANCELLED)
                self.assertIsNotNone(manager.store.connection.execute('SELECT workspace FROM task_details WHERE task_id=?', (task_id,)).fetchone())
            await manager.close()

    async def test_cancel_verification_waits_for_thread_to_finish(self):
        import threading
        from unittest.mock import patch
        from delegraft.verification import VerificationResult
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = TaskManager(root / 'state', FakeAdapter())
            manager.store.create('verify-task')
            manager.store.connection.execute('INSERT INTO task_details(task_id, workspace, base) VALUES (?, ?, ?)', ('verify-task', str(root), 'none'))
            manager.store.move('verify-task', State.CREATED, State.QUEUED)
            manager.store.move('verify-task', State.QUEUED, State.RUNNING)
            manager.store.move('verify-task', State.RUNNING, State.VERIFICATION_PENDING)
            entered, release = threading.Event(), threading.Event()
            def delayed(*_):
                entered.set()
                release.wait(5)
                return VerificationResult(('fake',), 0, b'', False, 0.1, False)
            with patch.object(manager, 'diff', return_value=(b'patch', [])), patch('delegraft.manager.verify', side_effect=delayed):
                task = asyncio.create_task(manager.verify_task('verify-task', ('fake',)))
                for _ in range(100):
                    if entered.is_set():
                        break
                    await asyncio.sleep(.01)
                self.assertTrue(entered.is_set())
                task.cancel()
                await asyncio.sleep(.05)
                self.assertFalse(task.done())
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 3)
                self.assertEqual(manager.store.state('verify-task'), State.INTERRUPTED)
            await manager.close()

    async def test_rate_limit_requires_explicit_same_model_retry(self):
        from delegraft.core import Capabilities, ProviderRateLimited
        class LimitedAdapter(FakeAdapter):
            def __init__(self):
                self.models = []
            def capabilities(self):
                return Capabilities(continuation=True)
            async def run(self, request):
                self.models.append(request.model)
                yield AgentEvent('step_start', {'type': 'step_start', 'sessionID': 'session-test'})
                if len(self.models) == 1:
                    raise ProviderRateLimited()
                (request.workspace / 'file').write_text('changed')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            (repo / 'file').write_text('original')
            git('add', 'file')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            adapter = LimitedAdapter()
            manager = TaskManager(root / 'state', adapter, execution_allowed=True)
            task_id = manager.submit(repo, root, 'fix', 'model-a')
            await manager.running[task_id]
            self.assertEqual(manager.result(task_id)['failure_kind'], 'rate_limited')
            self.assertEqual(adapter.models, ['model-a'])
            manager.retry_rate_limit(task_id, 'Continue the same task')
            await manager.running[task_id]
            self.assertEqual(adapter.models, ['model-a', 'model-a'])
            self.assertEqual(manager.store.state(task_id), State.VERIFICATION_PENDING)
            with self.assertRaises(ValueError):
                manager.retry_rate_limit(task_id, 'again')
            await manager.close()

    async def test_restart_marks_running_interrupted_without_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = TaskManager(root / 'state', FakeAdapter(), execution_allowed=True)
            manager.store.create('interrupted-task')
            manager.store.move('interrupted-task', State.CREATED, State.QUEUED)
            manager.store.move('interrupted-task', State.QUEUED, State.RUNNING)
            await manager.close()
            recovered = TaskManager(root / 'state', FakeAdapter(), execution_allowed=True)
            self.assertEqual(recovered.store.state('interrupted-task'), State.INTERRUPTED)
            self.assertEqual(recovered.running, {})
            await recovered.close()

    async def test_cancel_while_waiting_for_approval(self):
        from unittest.mock import patch
        from delegraft.workspace import Workspace
        class WaitingAdapter:
            async def run(self, request):
                yield AgentEvent('permission_request', {'request_id': 7, 'options': [{'optionId': 'reject', 'kind': 'reject_once'}]})
                await asyncio.Event().wait()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = TaskManager(root / 'state', WaitingAdapter(), execution_allowed=True)
            with patch('delegraft.manager.create_workspace', return_value=Workspace(root, 'base')):
                task_id = manager.submit(root, root, 'fixture', 'model')
                for _ in range(100):
                    if manager.store.state(task_id) == State.WAITING_FOR_APPROVAL:
                        break
                    await asyncio.sleep(.01)
                self.assertEqual(manager.store.state(task_id), State.WAITING_FOR_APPROVAL)
                await manager.cancel(task_id)
                self.assertEqual(manager.store.state(task_id), State.CANCELLED)
                self.assertNotIn(task_id, manager.pending_approvals)
            await manager.close()

    async def test_sensitive_approval_is_not_persisted_or_exposed(self):
        from unittest.mock import patch
        from delegraft.workspace import Workspace
        class SensitiveAdapter:
            async def run(self, request):
                yield AgentEvent('permission_request', {'request_id': 9, 'toolCall': {'api_key': 'synthetic-example-value'},
                    'options': [{'optionId': 'once', 'kind': 'allow_once'}]})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = TaskManager(root / 'state', SensitiveAdapter(), execution_allowed=True)
            with patch('delegraft.manager.create_workspace', return_value=Workspace(root, 'base')):
                task_id = manager.submit(root, root, 'fixture', 'model')
                await manager.running[task_id]
                self.assertEqual(manager.store.state(task_id), State.FAILED)
                self.assertNotIn(task_id, manager.pending_approvals)
                self.assertNotIn('synthetic-example-value', str(manager.store.events(task_id)))
            await manager.close()


class BlackboxManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_blackbox_result_is_recorded_for_review(self):
        from delegraft.isolation import IsolationUnavailable
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'program.py').write_text("print('correct')\n")
            manager = TaskManager(root / 'state', FakeAdapter())
            try:
                manager.store.create('task')
                manager.store.connection.execute('INSERT INTO task_details(task_id, workspace, base) VALUES (?, ?, ?)', ('task', str(root), 'none'))
                manager.store.move('task', State.CREATED, State.QUEUED)
                manager.store.move('task', State.QUEUED, State.RUNNING)
                manager.store.move('task', State.RUNNING, State.VERIFICATION_PENDING)
                with patch.object(manager, 'diff', return_value=(b'fixed patch', [])):
                    try:
                        result = await manager.verify_task('task', (), blackbox=('program.py', (((), b'correct\n'),)))
                    except IsolationUnavailable as exc:
                        self.skipTest(str(exc))
                    self.assertEqual(result.exit_code, 0)
                    self.assertEqual(manager.result('task')['state'], 'review_pending')
                    manager.review('task', 'accept')
                    self.assertEqual(manager.result('task')['review'], 'accept')
            finally:
                await manager.close()

    async def test_blackbox_is_fail_closed_without_isolation(self):
        from unittest.mock import patch
        from delegraft.cgroups import CgroupUnavailable
        from delegraft.isolation import IsolationUnavailable
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'program.py').write_text("print('correct')\n")
            manager = TaskManager(root / 'state', FakeAdapter())
            try:
                manager.store.create('task')
                manager.store.connection.execute('INSERT INTO task_details(task_id, workspace, base) VALUES (?, ?, ?)', ('task', str(root), 'none'))
                manager.store.move('task', State.CREATED, State.QUEUED)
                manager.store.move('task', State.QUEUED, State.RUNNING)
                manager.store.move('task', State.RUNNING, State.VERIFICATION_PENDING)
                with patch.object(manager, 'diff', return_value=(b'fixed patch', [])), \
                        patch('delegraft.isolation.CgroupLease.create', side_effect=CgroupUnavailable('unavailable')):
                    with self.assertRaises(IsolationUnavailable):
                        await manager.verify_task('task', (), blackbox=('program.py', (((), b'correct\n'),)))
                self.assertEqual(manager.result('task')['state'], 'interrupted')
            finally:
                await manager.close()

    async def test_blackbox_result_is_bound_to_workspace_digest(self):
        from delegraft.isolation import IsolationUnavailable

        class WriteProgram(FakeAdapter):
            async def run(self, request):
                (request.workspace / 'program.py').write_text("print('correct')\n")
                yield AgentEvent('text', {'type': 'text'})

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            (repo / 'file').write_text('original')
            git('add', 'file')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            manager = TaskManager(root / 'state', WriteProgram(), execution_allowed=True)
            try:
                task = manager.submit(repo, root, 'write program', 'model')
                await manager.running[task]
                try:
                    await manager.verify_task(task, (), blackbox=('program.py', (((), b'correct\n'),)))
                except IsolationUnavailable as exc:
                    self.skipTest(str(exc))
                workspace = Path(manager.store.connection.execute(
                    'SELECT workspace FROM task_details WHERE task_id=?', (task,)).fetchone()[0])
                (workspace / 'program.py').write_text("print('tampered')\n")
                with self.assertRaises(ValueError):
                    manager.review(task, 'accept')
            finally:
                await manager.close()
