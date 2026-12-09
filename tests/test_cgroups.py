import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from delegraft.cgroups import CgroupLease, CgroupUnavailable, recover_leases


@unittest.skipUnless(
    sys.platform.startswith("linux"), "cgroup v2 recovery is Linux-only"
)
class CgroupRecoveryTests(unittest.TestCase):
    def test_active_owner_is_not_killed(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            try:
                lease = CgroupLease.create(state)
            except CgroupUnavailable as exc:
                self.skipTest(str(exc))
            try:
                result = recover_leases(state)
                self.assertEqual(result[0]["status"], "active_owner")
                self.assertTrue(lease.path.exists())
            finally:
                lease.close()

    def test_crashed_owner_is_recovered_without_global_kill(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            state.mkdir(mode=0o700)
            owner_pid_file = root / "owner.pid"
            child_pid_file = root / "child.pid"
            code = """
import os, sys, time
from pathlib import Path
from delegraft.cgroups import CgroupLease
state = Path(sys.argv[1])
owner_file = Path(sys.argv[2])
child_file = Path(sys.argv[3])
lease = CgroupLease.create(state)
(lease.path / 'cgroup.procs').write_text(str(os.getpid()))
child = os.fork()
if child == 0:
    os.setsid()
    child_file.write_text(str(os.getpid()))
    time.sleep(30)
else:
    owner_file.write_text(str(os.getpid()))
    time.sleep(30)
"""
            owner = subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    code,
                    str(state),
                    str(owner_pid_file),
                    str(child_pid_file),
                ]
            )
            child_pid = None
            try:
                for _ in range(200):
                    if owner_pid_file.exists() and child_pid_file.exists():
                        break
                    time.sleep(0.02)
                if not owner_pid_file.exists() or not child_pid_file.exists():
                    self.skipTest("cgroup lease could not be created")
                child_pid = int(child_pid_file.read_text())
                owner.kill()
                owner.wait(timeout=5)
                result = recover_leases(state)
                self.assertEqual(result[0]["status"], "killed")
                procstat = Path(f"/proc/{child_pid}/stat")
                for _ in range(100):
                    if not procstat.exists() or procstat.read_text().split()[2] == "Z":
                        break
                    time.sleep(0.02)
                self.assertTrue(
                    not procstat.exists() or procstat.read_text().split()[2] == "Z"
                )
                self.assertEqual(list((state / "cgroup-leases").iterdir()), [])
            finally:
                if owner.poll() is None:
                    owner.kill()
                    owner.wait(timeout=5)
                if child_pid is not None:
                    try:
                        os.kill(child_pid, 9)
                    except ProcessLookupError:
                        pass
                recover_leases(state)

    def test_forged_marker_is_not_killed(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            ledger = state / "cgroup-leases"
            ledger.mkdir(mode=0o700)
            identifier = "c" * 32
            marker = ledger / (identifier + ".json")
            marker.write_text(
                '{"id":"%s","path":"/tmp/delegraft-%s","inode":0,"state":"active",'
                '"owner_pid":999999,"owner_start":"0"}' % (identifier, identifier)
            )
            result = recover_leases(state)
            self.assertEqual(result[0]["status"], "invalid")
            self.assertTrue(marker.exists())
