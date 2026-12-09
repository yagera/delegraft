import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from delegraft.codex_connection import ConnectionError, connect, disconnect


@unittest.skipUnless(os.name == "posix", "symlink and chmod checks are POSIX-specific")
class CodexConnectionTests(unittest.TestCase):
    def test_preview_backup_idempotency_and_disconnect(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "config.toml"
            original = 'model = "model-a"\n[mcp_servers.other]\ncommand = "existing"\n'
            path.write_text(original)
            state = root / "state"
            state.mkdir(mode=0o700)
            executable = Path(sys.executable).absolute()
            self.assertEqual(connect(path, executable, state)["status"], "preview")
            self.assertEqual(path.read_text(), original)
            result = connect(path, executable, state, confirm=True)
            self.assertEqual(Path(result["backup"]).read_text(), original)
            self.assertEqual(os.stat(result["backup"]).st_mode & 0o777, 0o600)
            parsed = tomllib.loads(path.read_text())
            self.assertIn("other", parsed["mcp_servers"])
            self.assertEqual(
                connect(path, executable, state, confirm=True)["status"],
                "already_connected",
            )
            self.assertEqual(disconnect(path)["status"], "preview")
            disconnect(path, confirm=True)
            self.assertEqual(path.read_text(), original)
            self.assertEqual(
                disconnect(path, confirm=True)["status"], "already_disconnected"
            )

    def test_refuses_unmanaged_or_modified_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "config.toml"
            path.write_text('[mcp_servers.delegraft]\ncommand="other"\n')
            state = root / "state"
            state.mkdir(mode=0o700)
            with self.assertRaises(ConnectionError):
                connect(path, Path(sys.executable).absolute(), state, confirm=True)
            self.assertIn("other", path.read_text())
            path.write_text("")
            connect(path, Path(sys.executable).absolute(), state, confirm=True)
            path.write_text(path.read_text().replace('"mcp"', '"changed"'))
            with self.assertRaises(ConnectionError):
                disconnect(path, confirm=True)
            self.assertIn("changed", path.read_text())

    def test_refuses_insecure_state_and_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "config.toml"
            target = root / "target"
            target.write_text("")
            path.symlink_to(target)
            with self.assertRaises(ConnectionError):
                connect(path, Path(sys.executable).absolute(), root, confirm=True)
            path.unlink()
            os.chmod(root, 0o755)
            with self.assertRaises(ConnectionError):
                connect(path, Path(sys.executable).absolute(), root, confirm=True)

    def test_cli_preview_connect_disconnect(self):
        import json
        import subprocess

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            config.write_text('model = "fixture"\n')
            state = root / "state"
            state.mkdir(mode=0o700)
            base = [sys.executable, "-c", "from delegraft.cli import main; main()"]
            args = [
                "connect",
                "codex",
                "--config",
                str(config),
                "--state-dir",
                str(state),
                "--executable",
                sys.executable,
            ]
            result = subprocess.run(
                [*base, *args], capture_output=True, text=True, check=True
            )
            self.assertEqual(json.loads(result.stdout)["status"], "preview")
            self.assertNotIn("mcp_servers", config.read_text())
            subprocess.run([*base, *args, "--confirm"], capture_output=True, check=True)
            self.assertIn("mcp_servers.delegraft", config.read_text())
            subprocess.run(
                [*base, "disconnect", "codex", "--config", str(config), "--confirm"],
                capture_output=True,
                check=True,
            )
            self.assertEqual(config.read_text(), 'model = "fixture"\n')
