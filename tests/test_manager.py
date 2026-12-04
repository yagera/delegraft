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
            self.assertEqual(manager.result(task_id)['provider_usage']['input'], 42)
            self.assertEqual(manager.result(task_id)['provider_usage']['reported_cost'], 0)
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
