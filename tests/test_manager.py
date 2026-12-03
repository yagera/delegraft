import asyncio
import subprocess
import tempfile
import unittest
from pathlib import Path

from delegraft.core import AgentEvent, State
from delegraft.manager import TaskManager
from delegraft.ownership import OwnershipError


class FakeAdapter:
    async def run(self, request):
        (request.workspace / 'file').write_text('changed')
        yield AgentEvent('text', {'type': 'text', 'text': 'secret-test-value'})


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
            self.assertNotIn('secret-test-value', str(manager.store.events(task_id)))
            self.assertEqual((repo / 'file').read_text(), 'original')
            await manager.close()
            restarted = TaskManager(state, FakeAdapter())
            self.assertEqual(restarted.store.state(task_id), State.VERIFICATION_PENDING)
            await restarted.close()

    async def test_execution_disabled(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = TaskManager(Path(directory), FakeAdapter())
            with self.assertRaises(PermissionError):
                manager.submit(Path(directory), Path(directory), 'fix', 'model')
            await manager.close()
