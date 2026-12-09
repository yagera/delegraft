import os
import sys
import tempfile
import unittest
from pathlib import Path
from delegraft.verification import load_blackbox_cases, verify


class VerificationTests(unittest.TestCase):
    def test_failure_and_output_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            result = verify(
                Path(directory),
                (sys.executable, "-c", 'print("x" * 100); exit(7)'),
                max_output=10,
            )
            self.assertEqual(result.exit_code, 7)
            self.assertTrue(result.truncated)
            self.assertEqual(len(result.output), 10)

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            result = verify(
                Path(directory),
                (sys.executable, "-c", "import time; time.sleep(10)"),
                timeout=0.1,
            )
            self.assertTrue(result.timed_out)
            self.assertIsNone(result.exit_code)

    def test_blackbox_cases_are_strict_and_bounded(self):
        import json

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.json"
            path.write_text(json.dumps([{"args": ["3"], "stdout": "6\n"}]))
            cases = load_blackbox_cases(path)
            self.assertEqual(cases, ((("3",), b"6\n"),))
            path.write_text(
                json.dumps([{"args": ["3"], "stdout": "6\n", "extra": True}])
            )
            with self.assertRaises(ValueError):
                load_blackbox_cases(path)
            path.write_text(json.dumps([{"args": "3", "stdout": "6\n"}]))
            with self.assertRaises(ValueError):
                load_blackbox_cases(path)
            if os.name != "nt":
                path.unlink()
                path.symlink_to(Path(directory) / "missing")
                with self.assertRaises(ValueError):
                    load_blackbox_cases(path)
