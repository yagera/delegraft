import sys
import tempfile
import unittest
from pathlib import Path
from delegraft.verification import verify


class VerificationTests(unittest.TestCase):
    def test_failure_and_output_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            result = verify(Path(directory), (sys.executable, '-c', 'print("x" * 100); exit(7)'), max_output=10)
            self.assertEqual(result.exit_code, 7)
            self.assertTrue(result.truncated)
            self.assertEqual(len(result.output), 10)

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            result = verify(Path(directory), (sys.executable, '-c', 'import time; time.sleep(10)'), timeout=0.1)
            self.assertTrue(result.timed_out)
            self.assertIsNone(result.exit_code)
