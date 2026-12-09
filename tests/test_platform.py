import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from delegraft.platform.contracts import PlatformSecurityError
from delegraft.platform.factory import (
    get_capabilities,
    get_executables,
    get_file_security,
    get_local_ipc,
    get_paths,
)
from delegraft.platform.paths import PlatformPaths


class PlatformLayerTests(unittest.TestCase):
    def test_capabilities_have_no_false_protected_claim(self):
        capabilities = get_capabilities()
        self.assertIn(capabilities.architecture, {"x86_64", "arm64", "x86", "unknown"})
        if not capabilities.protected_verification:
            self.assertFalse(capabilities.protected_verification)
        self.assertIsInstance(capabilities.as_dict(), dict)
        self.assertEqual(capabilities.runtime_verified, ())
        self.assertFalse(capabilities.protected_verification)
        self.assertIn("bubblewrap", capabilities.detected + capabilities.unsupported)

    def test_paths_honour_explicit_overrides(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state"
            config = Path(directory) / "config"
            cache = Path(directory) / "cache"
            with patch.dict(
                os.environ,
                {
                    "DELEGRAFT_STATE_DIR": str(state),
                    "DELEGRAFT_CONFIG_DIR": str(config),
                    "DELEGRAFT_CACHE_DIR": str(cache),
                },
            ):
                paths = PlatformPaths.current()
                self.assertEqual(paths.state, state)
                self.assertEqual(paths.config, config)
                self.assertEqual(paths.cache, cache)
                self.assertEqual(get_paths().state, state)

    def test_executable_discovery_is_portable(self):
        found = get_executables().find(sys.executable) or get_executables().find(
            "python"
        )
        self.assertTrue(found)
        self.assertTrue(
            get_executables().find("definitely-not-a-real-executable") is None
        )

    def test_file_security_can_prepare_private_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state"
            prepared = get_file_security().prepare_directory(state, create=True)
            self.assertEqual(prepared, state)
            self.assertTrue(state.is_dir())

    @unittest.skipUnless(os.name == "nt", "Windows ACL semantics")
    def test_windows_acl_private_file_is_not_claimed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state"
            path.write_text("synthetic")
            with self.assertRaises(PlatformSecurityError):
                get_file_security().private_regular_file(path)

    def test_local_ipc_capability_is_explicit(self):
        self.assertIn(get_local_ipc().name, {"unix-socket", "unsupported"})
        self.assertIsInstance(get_local_ipc().available(), bool)

    def test_doctor_reports_platform_and_capabilities(self):
        import contextlib
        import io
        from delegraft.cli import main

        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "sys.argv",
                [
                    "delegraft",
                    "doctor",
                    "--json",
                    "--platform",
                    "--capabilities",
                    "--codex",
                    "python",
                    "--opencode",
                    "python",
                ],
            ),
            patch.dict(os.environ, {"DELEGRAFT_STATE_DIR": directory}),
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                main()
        data = json.loads(output.getvalue())
        self.assertIn("platform", data)
        self.assertIn("capabilities", data)
        self.assertIn("process_containment", data["capabilities"])
