import asyncio
import os
import tempfile
import unittest
from pathlib import Path

from delegraft.control import ControlError, cancel_task, close_control, start_control
from delegraft.core import State


class FakeManager:
    def __init__(self):
        self.cancelled = None
        self.store = self

    async def cancel(self, task_id):
        if self.cancelled is not None:
            raise KeyError(task_id)
        self.cancelled = task_id

    def state(self, task_id):
        return State.CANCELLED


@unittest.skipUnless(os.name == "posix", "Unix-socket cancellation is POSIX-only")
class ControlTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_and_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = FakeManager()
            control = await start_control(root, manager)
            task_id = "a" * 32
            result = await cancel_task(root, task_id)
            self.assertEqual(result["state"], "cancelled")
            self.assertEqual(
                (await cancel_task(root, task_id))["error"], "not_found_or_not_running"
            )
            await close_control(*control)
            with self.assertRaises(ControlError):
                await cancel_task(root, task_id)

    async def test_insecure_directory_and_file_not_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            os.chmod(root, 0o755)
            with self.assertRaises(ControlError):
                await start_control(root, FakeManager())
            os.chmod(root, 0o700)
            marker = root / "control.sock"
            marker.write_text("keep")
            with self.assertRaises(ControlError):
                await start_control(root, FakeManager())
            self.assertEqual(marker.read_text(), "keep")

    async def test_cli_cancel_and_invalid_id(self):
        import json
        import sys

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = FakeManager()
            control = await start_control(root, manager)
            try:
                args = [
                    sys.executable,
                    "-c",
                    "from delegraft.cli import main; main()",
                    "task",
                    "cancel",
                    "b" * 32,
                    "--state-dir",
                    str(root),
                ]
                process = await asyncio.create_subprocess_exec(
                    *args,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await asyncio.wait_for(process.communicate(), 10)
                self.assertEqual(process.returncode, 0)
                self.assertEqual(json.loads(stdout)["state"], "cancelled")
                with self.assertRaises(ControlError):
                    await cancel_task(root, "../../invalid")
            finally:
                await close_control(*control)
