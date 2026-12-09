import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

from delegraft.apply import apply, preview, rollback
from delegraft.core import AgentEvent
from delegraft.manager import TaskManager


class FakeAdapter:
    async def run(self, request):
        (request.workspace / "file.txt").write_text("after\n")
        yield AgentEvent("step_finish", {"type": "step_finish"})


class ApplyTests(unittest.IsolatedAsyncioTestCase):
    async def test_preview_apply_and_exact_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                return subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

            git("init", "-q")
            (repo / "file.txt").write_text("before\n")
            git("add", "file.txt")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            manager = TaskManager(root / "state", FakeAdapter(), execution_allowed=True)
            task = manager.submit(repo, root, "fix", "model")
            await manager.running[task]
            with self.assertRaises(ValueError):
                preview(manager.store, task, repo)
            await manager.verify_task(task, (sys.executable, "-c", "pass"))
            manager.review(task, "accept")
            import json

            def cli(*args):
                return subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "from delegraft.cli import main; main()",
                        *args,
                    ],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                ).stdout

            listing = json.loads(
                cli("task", "list", "--state-dir", str(root / "state"))
            )
            self.assertEqual(listing[0]["task_id"], task)
            self.assertEqual(
                json.loads(
                    cli("task", "status", task, "--state-dir", str(root / "state"))
                )["state"],
                "accepted",
            )
            self.assertIn(
                "+after", cli("task", "diff", task, "--state-dir", str(root / "state"))
            )
            self.assertIn(
                "observed_steps",
                json.loads(cli("metrics", task, "--state-dir", str(root / "state"))),
            )
            patch, digest = preview(manager.store, task, repo)
            self.assertIn(b"+after", patch)
            workspace = Path(
                manager.store.connection.execute(
                    "select workspace from task_details where task_id=?", (task,)
                ).fetchone()[0]
            )
            (workspace / "file.txt").write_text("tampered after acceptance\n")
            with self.assertRaises(ValueError):
                preview(manager.store, task, repo)
            (workspace / "file.txt").write_text("after\n")
            with self.assertRaises(ValueError):
                apply(manager.store, task, repo, "wrong")
            (repo / "user.txt").write_text("keep")
            with self.assertRaises(ValueError):
                apply(manager.store, task, repo, digest)
            self.assertEqual((repo / "user.txt").read_text(), "keep")
            (repo / "user.txt").unlink()
            apply(manager.store, task, repo, digest)
            self.assertEqual((repo / "file.txt").read_text(), "after\n")
            (repo / "file.txt").write_text("user edit\n")
            with self.assertRaises(ValueError):
                rollback(manager.store, task, repo, digest)
            (repo / "file.txt").write_text("after\n")
            rollback(manager.store, task, repo, digest)
            self.assertEqual((repo / "file.txt").read_text(), "before\n")
            (repo / "extra").write_text("new commit")
            git("add", "extra")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "next",
            )
            with self.assertRaisesRegex(ValueError, "HEAD"):
                preview(manager.store, task, repo)
            await manager.close()

    async def test_modified_workspace_cannot_be_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

            git("init", "-q")
            (repo / "file.txt").write_text("before\n")
            git("add", "file.txt")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            manager = TaskManager(root / "state", FakeAdapter(), execution_allowed=True)
            task = manager.submit(repo, root, "fix", "model")
            await manager.running[task]
            await manager.verify_task(task, (sys.executable, "-c", "pass"))
            workspace = Path(
                manager.store.connection.execute(
                    "select workspace from task_details where task_id=?", (task,)
                ).fetchone()[0]
            )
            (workspace / "file.txt").write_text("tampered\n")
            with self.assertRaises(ValueError):
                manager.review(task, "accept")
            await manager.close()

    @unittest.skipUnless(os.name == "posix", "POSIX symlink semantics")
    def test_changed_path_symlink_is_rejected(self):
        from delegraft.apply import _validate_paths

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            workspace = root / "workspace"
            outside = root / "outside"
            for item in (project, workspace, outside):
                item.mkdir()
            (project / "link").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                _validate_paths(project, workspace, ["link/file"])
            with self.assertRaises(ValueError):
                _validate_paths(project, workspace, ["../file"])

    async def test_cli_preview_apply_and_reverse(self):
        import re

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

            git("init", "-q")
            (repo / "file.txt").write_text("before\n")
            git("add", "file.txt")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            manager = TaskManager(root / "state", FakeAdapter(), execution_allowed=True)
            task = manager.submit(repo, root, "fix", "model")
            await manager.running[task]
            await manager.verify_task(task, (sys.executable, "-c", "pass"))
            manager.review(task, "accept")
            await manager.close()
            base = [
                sys.executable,
                "-c",
                "from delegraft.cli import main; main()",
                "task",
                "apply",
                task,
                "--state-dir",
                str(root / "state"),
                "--project",
                str(repo),
            ]
            result = subprocess.run(base, capture_output=True, text=True, check=True)
            digest = re.search(r"SHA-256: ([0-9a-f]{64})", result.stdout).group(1)
            self.assertEqual((repo / "file.txt").read_text(), "before\n")
            subprocess.run(
                [*base, "--confirm", digest], capture_output=True, check=True
            )
            self.assertEqual((repo / "file.txt").read_text(), "after\n")
            subprocess.run(
                [*base, "--reverse", "--confirm", digest],
                capture_output=True,
                check=True,
            )
            self.assertEqual((repo / "file.txt").read_text(), "before\n")
