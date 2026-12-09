import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class OpenCodeServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opencode = shutil.which("opencode")
        if not cls.opencode:
            raise unittest.SkipTest("OpenCode is not installed")

    def test_standalone_auth_list_avoids_managed_service(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = dict(
                os.environ,
                HOME=str(root / "home"),
                XDG_CONFIG_HOME=str(root / "config"),
                XDG_DATA_HOME=str(root / "data"),
                XDG_STATE_HOME=str(root / "state"),
                XDG_CACHE_HOME=str(root / "cache"),
            )
            for name in ("home", "config", "data", "state", "cache"):
                (root / name).mkdir(mode=0o700)
            result = subprocess.run(
                [self.opencode, "--standalone", "auth", "list"],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Managed service port", result.stderr)
            self.assertIn("No authenticated integrations", result.stdout)

    def test_standalone_paths_are_under_identity_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("home", "config", "data", "state", "cache"):
                (root / name).mkdir(mode=0o700)
            env = dict(
                os.environ,
                HOME=str(root / "home"),
                XDG_CONFIG_HOME=str(root / "config"),
                XDG_DATA_HOME=str(root / "data"),
                XDG_STATE_HOME=str(root / "state"),
                XDG_CACHE_HOME=str(root / "cache"),
            )
            result = subprocess.run(
                [self.opencode, "debug", "paths"],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for line in result.stdout.splitlines():
                if line.startswith(("data ", "cache ", "config ", "state ")):
                    path = line.split(None, 1)[1]
                    self.assertTrue(path.startswith(str(root)), path)
