import json
import subprocess
import sys
import unittest
from pathlib import Path

from delegraft.cgroups import CgroupLease, CgroupUnavailable


class PreviewE2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            lease = CgroupLease.create()
        except CgroupUnavailable as exc:
            raise unittest.SkipTest(str(exc)) from exc
        lease.close()

    def test_deterministic_preview_scenario(self):
        root = Path(__file__).resolve().parents[1]
        script = root / "scripts" / "e2e_preview.py"
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads(result.stdout[result.stdout.index("{") :])
        self.assertEqual(evidence["mode"], "deterministic-fake")
        self.assertEqual(evidence["result"]["first_verification"], 1)
        self.assertEqual(evidence["result"]["second_verification"], 0)
        self.assertEqual(evidence["result"]["state"], "accepted")
        self.assertEqual(evidence["applied_value"], "print(42)")
        self.assertEqual(evidence["rolled_back_value"], "print(0)")
