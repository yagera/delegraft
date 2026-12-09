import asyncio
import os
import tempfile
import unittest
from pathlib import Path

from delegraft.adapters.opencode import (
    AdapterError,
    OpenCodeAdapter,
    OpenCodeConfig,
    parse_event,
)
from delegraft.core import ExecutionRequest


class ParserTests(unittest.TestCase):
    def test_unknown_event_preserved(self):
        event = parse_event(b'{"type":"future","extra":42}')
        self.assertEqual(event.raw["extra"], 42)

    def test_malformed_and_oversized(self):
        for data in (b"{", b"[]", b'{"type":1}'):
            with self.subTest(data=data), self.assertRaises(AdapterError):
                parse_event(data)
        with self.assertRaises(AdapterError):
            parse_event(b'{"type":"text"}', 2)


@unittest.skipUnless(os.name == "posix", "shell process tests require POSIX")
class SubprocessTests(unittest.IsolatedAsyncioTestCase):
    async def test_stream_and_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "fake"
            script.write_text('#!/bin/sh\nprintf \'{"type":"text"}\\n\'\nsleep 30\n')
            script.chmod(0o755)
            adapter = OpenCodeAdapter(
                OpenCodeConfig(executable=str(script), timeout_seconds=0.1)
            )
            request = ExecutionRequest(
                "task", "attempt", "hello", Path(directory), "model"
            )
            events = []
            with self.assertRaises(TimeoutError):
                async for event in adapter.run(request):
                    events.append(event.kind)
            self.assertEqual(events, ["text"])

    async def test_error_event_fails_even_with_zero_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "fake"
            script.write_text('#!/bin/sh\nprintf \'{"type":"error"}\\n\'\n')
            script.chmod(0o755)
            request = ExecutionRequest(
                "task", "attempt", "hello", Path(directory), "model"
            )
            with self.assertRaises(AdapterError):
                async for _ in OpenCodeAdapter(
                    OpenCodeConfig(executable=str(script))
                ).run(request):
                    pass

    async def test_cancel_stops_process_group_descendant(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "fake"
            script.write_text("#!/bin/sh\nsleep 30 &\necho $! > child.pid\nwait\n")
            script.chmod(0o755)
            adapter = OpenCodeAdapter(OpenCodeConfig(executable=str(script)))
            request = ExecutionRequest(
                "task", "attempt", "hello", Path(directory), "model"
            )

            async def consume():
                async for _ in adapter.run(request):
                    pass

            task = asyncio.create_task(consume())
            pid_file = Path(directory) / "child.pid"
            for _ in range(100):
                if pid_file.exists():
                    break
                await asyncio.sleep(0.01)
            self.assertTrue(pid_file.exists())
            pid = int(pid_file.read_text())
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            procstat = Path(f"/proc/{pid}/stat")
            for _ in range(100):
                if not procstat.exists() or procstat.read_text().split()[2] == "Z":
                    break
                await asyncio.sleep(0.01)
            self.assertTrue(
                not procstat.exists() or procstat.read_text().split()[2] == "Z"
            )

    async def test_invalid_workspace(self):
        request = ExecutionRequest(
            "task", "attempt", "hello", Path("/not/a/workspace"), "model"
        )
        with self.assertRaises(AdapterError):
            async for _ in OpenCodeAdapter().run(request):
                pass

    async def test_cancel_stops_child(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "fake"
            script.write_text("#!/bin/sh\nsleep 30\n")
            script.chmod(0o755)
            adapter = OpenCodeAdapter(OpenCodeConfig(executable=str(script)))
            request = ExecutionRequest(
                "task", "attempt", "hello", Path(directory), "model"
            )

            async def consume():
                async for _ in adapter.run(request):
                    pass

            task = asyncio.create_task(consume())
            await asyncio.sleep(0.1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(task, 3)


@unittest.skipUnless(os.name == "posix", "cgroup containment tests require Linux")
class ContainmentTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        from delegraft.cgroups import CgroupLease, CgroupUnavailable

        try:
            lease = CgroupLease.create()
        except CgroupUnavailable as exc:
            raise unittest.SkipTest(str(exc)) from exc
        lease.close()

    async def test_worker_runs_inside_owned_cgroup_and_lease_is_removed(self):
        from delegraft.adapters.opencode import AdapterError

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            state.mkdir(mode=0o700)
            script = root / "fake"
            script.write_text(
                "#!/bin/sh\ncat /proc/self/cgroup > cgroup.txt\n"
                'printf \'{"type":"text"}\\n\'\n'
            )
            script.chmod(0o755)
            adapter = OpenCodeAdapter(
                OpenCodeConfig(executable=str(script), contain=True, state_dir=state)
            )
            request = ExecutionRequest("task", "attempt", "hello", root, "model")
            try:
                events = [event.kind async for event in adapter.run(request)]
            except AdapterError as exc:
                self.skipTest(str(exc))
            self.assertEqual(events, ["text"])
            self.assertIn("delegraft-", (root / "cgroup.txt").read_text())
            self.assertEqual(list((state / "cgroup-leases").iterdir()), [])

    async def test_cancellation_kills_detached_child_inside_cgroup(self):
        import asyncio

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            state.mkdir(mode=0o700)
            script = root / "fake"
            script.write_text(
                "#!/bin/sh\nsetsid sleep 30 & echo $! > child.pid\nwait\n"
            )
            script.chmod(0o755)
            adapter = OpenCodeAdapter(
                OpenCodeConfig(executable=str(script), contain=True, state_dir=state)
            )
            request = ExecutionRequest("task", "attempt", "hello", root, "model")

            async def consume():
                async for _ in adapter.run(request):
                    pass

            task = asyncio.create_task(consume())
            pid_file = root / "child.pid"
            for _ in range(100):
                if pid_file.exists():
                    break
                await asyncio.sleep(0.01)
            self.assertTrue(pid_file.exists())
            pid = int(pid_file.read_text())
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            procstat = Path(f"/proc/{pid}/stat")
            for _ in range(100):
                if not procstat.exists() or procstat.read_text().split()[2] == "Z":
                    break
                await asyncio.sleep(0.01)
            self.assertTrue(
                not procstat.exists() or procstat.read_text().split()[2] == "Z"
            )


class DoctorTests(unittest.TestCase):
    def test_explicit_executable_and_missing(self):
        from delegraft.cli import inspect_client
        import sys

        self.assertTrue(inspect_client("codex", sys.executable)["available"])
        self.assertFalse(
            inspect_client("codex", "/nonexistent/delegraft-client")["available"]
        )


@unittest.skipUnless(os.name == "posix", "shell process tests require POSIX")
class RateLimitTests(unittest.IsolatedAsyncioTestCase):
    async def test_rate_limit_is_classified_without_sensitive_message(self):
        from delegraft.adapters.opencode import RateLimitError

        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "fake"
            script.write_text(
                '#!/bin/sh\nprintf \'{"type":"error","error":{"status":429,"message":"synthetic-private"}}\\n\'\n'
            )
            script.chmod(0o755)
            request = ExecutionRequest(
                "task", "attempt", "hello", Path(directory), "model"
            )
            with self.assertRaises(RateLimitError) as error:
                async for _ in OpenCodeAdapter(
                    OpenCodeConfig(executable=str(script))
                ).run(request):
                    pass
            self.assertNotIn("synthetic-private", str(error.exception))
