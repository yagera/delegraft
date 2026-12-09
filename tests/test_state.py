import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from delegraft.core import AgentEvent
from delegraft.manager import TaskManager
from delegraft.state import (
    StateSecurityError,
    prepare_database,
    prepare_state_directory,
)


class FakeAdapter:
    pass


class WritingAdapter:
    async def run(self, request):
        (request.workspace / "file").write_text("changed")
        yield AgentEvent("text", {"type": "text", "text": "worker-content"})


@unittest.skipUnless(os.name == "posix", "POSIX ownership and mode tests")
class StateSecurityTests(unittest.TestCase):
    def test_rejects_public_state_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state"
            state.mkdir(mode=0o755)
            with self.assertRaises(StateSecurityError):
                TaskManager(state, FakeAdapter())

    def test_rejects_symlinked_state_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir(mode=0o700)
            link = root / "state"
            link.symlink_to(target, target_is_directory=True)
            with self.assertRaises(StateSecurityError):
                TaskManager(link, FakeAdapter())

    def test_rejects_symlinked_database(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            target = state / "outside"
            target.write_text("outside")
            (state / "tasks.sqlite3").symlink_to(target)
            with self.assertRaises(StateSecurityError):
                prepare_database(state)

    def test_creates_private_database_and_lock_files(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state"
            manager = TaskManager(state, FakeAdapter())
            try:
                for name in (
                    "tasks.sqlite3",
                    "tasks.sqlite3-wal",
                    "tasks.sqlite3-shm",
                    "owner.lock",
                ):
                    path = state / name
                    if path.exists():
                        self.assertFalse(path.is_symlink())
                        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600, name)
                self.assertEqual(stat.S_IMODE(state.stat().st_mode), 0o700)
            finally:
                manager.store.close()
                manager.lock.close()

    def test_does_not_change_process_umask(self):
        old = os.umask(0o022)
        try:
            with tempfile.TemporaryDirectory() as directory:
                state = Path(directory) / "state"
                manager = TaskManager(state, FakeAdapter())
                try:
                    current = os.umask(0o022)
                    os.umask(current)
                    self.assertEqual(current, 0o022)
                finally:
                    manager.store.close()
                    manager.lock.close()
        finally:
            os.umask(old)

    def test_missing_directory_is_not_created_for_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(StateSecurityError):
                prepare_state_directory(Path(directory) / "missing", create=False)


class PersistenceSecretTests(unittest.IsolatedAsyncioTestCase):
    async def test_prompt_and_verifier_output_are_not_persisted(self):
        secret = "synthetic-prompt-and-output-marker"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            (repo / "file").write_text("original")
            subprocess.run(["git", "-C", str(repo), "add", "file"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    "commit",
                    "-qm",
                    "initial",
                ],
                check=True,
            )
            state = root / "state"
            manager = TaskManager(state, WritingAdapter(), execution_allowed=True)
            try:
                task = manager.submit(repo, root, secret, "model")
                await manager.running[task]
                await manager.verify_task(
                    task, (sys.executable, "-c", f"print({secret!r})")
                )
                result = manager.result(task)
                self.assertNotIn(secret, str(result))
                self.assertNotIn(
                    secret.encode(), (state / "tasks.sqlite3").read_bytes()
                )
                self.assertNotIn(
                    secret.encode(),
                    (state / "tasks.sqlite3-wal").read_bytes()
                    if (state / "tasks.sqlite3-wal").exists()
                    else b"",
                )
            finally:
                await manager.close()
