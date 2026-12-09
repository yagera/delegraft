import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from delegraft.cli import main


class TrustedCliTests(unittest.TestCase):
    def test_explicit_opt_in_configures_single_project(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            worktrees = root / "worktrees"
            worktrees.mkdir()
            verifier = root / "verify.py"
            verifier.write_text("pass")
            args = [
                "delegraft",
                "mcp",
                "serve",
                "--trusted-local",
                "--project",
                str(repo),
                "--worktrees",
                str(worktrees),
                "--verifier",
                str(verifier),
                "--opencode",
                sys.executable,
            ]
            with (
                patch.object(sys, "argv", args),
                patch("delegraft.mcp_server.serve") as serve,
            ):
                main()
            settings = serve.call_args.args[0]
            self.assertEqual(settings["repo"].resolve(), repo.resolve())
            self.assertEqual(settings["verification"][-1], str(verifier.resolve()))

    def test_no_opt_in_defaults_to_observe(self):
        with (
            patch.object(sys, "argv", ["delegraft", "mcp", "serve"]),
            patch("delegraft.mcp_server.serve") as serve,
        ):
            main()
        self.assertIsNone(serve.call_args.args[0])

    def test_agent_config_overrides_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            worktrees = root / "worktrees"
            worktrees.mkdir()
            verifier = root / "verify.py"
            verifier.write_text("pass")
            config = root / "agent.toml"
            config.write_text(
                '[agent]\nmodel = "configured/model"\ntimeout_seconds = 17\nmax_repair_rounds = 2\n'
            )
            args = [
                "delegraft",
                "mcp",
                "serve",
                "--trusted-local",
                "--project",
                str(repo),
                "--worktrees",
                str(worktrees),
                "--verifier",
                str(verifier),
                "--opencode",
                sys.executable,
                "--config",
                str(config),
            ]
            with (
                patch.object(sys, "argv", args),
                patch("delegraft.mcp_server.serve") as serve,
            ):
                main()
            settings = serve.call_args.args[0]
            self.assertEqual(settings["model"], "configured/model")
            self.assertEqual(settings["timeout"], 17)
            self.assertEqual(settings["max_repair_rounds"], 2)

    def test_blackbox_verification_settings(self):
        import json

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            worktrees = root / "worktrees"
            worktrees.mkdir()
            cases = root / "cases.json"
            cases.write_text(json.dumps([{"args": [], "stdout": "ok\n"}]))
            args = [
                "delegraft",
                "mcp",
                "serve",
                "--trusted-local",
                "--project",
                str(repo),
                "--worktrees",
                str(worktrees),
                "--verification-mode",
                "blackbox",
                "--blackbox-program",
                "program.py",
                "--blackbox-cases",
                str(cases),
                "--opencode",
                sys.executable,
            ]
            with (
                patch.object(sys, "argv", args),
                patch("delegraft.mcp_server.serve") as serve,
            ):
                main()
            settings = serve.call_args.args[0]
            self.assertEqual(settings["verification_mode"], "blackbox")
            self.assertEqual(settings["blackbox_cases"], (((), b"ok\n"),))
