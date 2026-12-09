import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from delegraft.isolation import IsolationUnavailable, run_offline


@unittest.skipUnless(
    sys.platform.startswith("linux")
    and shutil.which("bwrap")
    and Path("/usr/bin/python3").exists(),
    "Linux bubblewrap and system Python required",
)
class IsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory:
            try:
                probe = run_offline(Path(directory), ("/usr/bin/true",), timeout=5)
            except IsolationUnavailable as exc:
                raise unittest.SkipTest(str(exc)) from exc
            if probe.exit_code != 0:
                raise unittest.SkipTest(
                    "Required bubblewrap namespaces are unavailable"
                )

    def test_workspace_visible_and_external_file_and_network_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            (workspace / "inside").write_text("inside")
            outside = root / "verifier"
            outside.write_text("safe")
            (workspace / "escape").symlink_to(outside)
            code = f"""import json, pathlib, socket
outside = pathlib.Path({str(outside)!r})
result = {{'inside': pathlib.Path('/workspace/inside').read_text() == 'inside'}}
try:
    outside.read_text()
    result['outside_read'] = True
except OSError:
    result['outside_read'] = False
try:
    outside.write_text('changed')
    result['outside_write'] = True
except OSError:
    result['outside_write'] = False
try:
    pathlib.Path('/workspace/escape').read_text()
    result['symlink_read'] = True
except OSError:
    result['symlink_read'] = False
s = socket.socket(); s.settimeout(.5)
result['network'] = s.connect_ex(('1.1.1.1', 53)) == 0
print(json.dumps(result))
"""
            result = run_offline(workspace, ("/usr/bin/python3", "-c", code), timeout=5)
            self.assertEqual(result.exit_code, 0, result.output)
            data = json.loads(result.output)
            self.assertEqual(
                data,
                {
                    "inside": True,
                    "outside_read": False,
                    "outside_write": False,
                    "symlink_read": False,
                    "network": False,
                },
            )
            self.assertEqual(outside.read_text(), "safe")

    def test_refuses_non_system_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "worker"
            executable.write_text("not executable")
            with self.assertRaises(ValueError):
                run_offline(Path(directory), (str(executable),))

    def test_detached_namespace_child_does_not_survive_timeout(self):
        import time

        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            code = (
                "import os,time,pathlib; "
                "pid=os.fork(); "
                "(os.setsid(),time.sleep(1.5),pathlib.Path('/workspace/escaped').write_text('bad')) if pid==0 else time.sleep(10)"
            )
            result = run_offline(
                workspace, ("/usr/bin/python3", "-c", code), timeout=0.3
            )
            self.assertTrue(result.timed_out)
            time.sleep(1.7)
            self.assertFalse((workspace / "escaped").exists())

    def test_cgroup_failure_is_fail_closed(self):
        from unittest.mock import patch
        from delegraft.cgroups import CgroupUnavailable

        with tempfile.TemporaryDirectory() as directory:
            with patch(
                "delegraft.isolation.CgroupLease.create",
                side_effect=CgroupUnavailable("unavailable"),
            ):
                with self.assertRaises(IsolationUnavailable):
                    run_offline(Path(directory), ("/usr/bin/true",))

    def test_launcher_enters_group_before_exec(self):
        import subprocess
        import sys
        import delegraft._cgroup_exec as launcher

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            group = root / "group"
            group.mkdir()
            (group / "cgroup.procs").write_text("")
            code = "import os,pathlib,sys; print(pathlib.Path(sys.argv[1]).read_text() == str(os.getpid()))"
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    launcher.__file__,
                    str(group),
                    sys.executable,
                    "-I",
                    "-S",
                    "-c",
                    code,
                    str(group / "cgroup.procs"),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=5,
            )
            self.assertEqual(result.stdout.strip(), "True")

    def test_real_child_is_inside_lease_before_execution(self):
        import subprocess
        import sys
        import delegraft._cgroup_exec as launcher
        from delegraft.cgroups import CgroupLease

        lease = CgroupLease.create()
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    launcher.__file__,
                    str(lease.path),
                    "/usr/bin/python3",
                    "-I",
                    "-S",
                    "-c",
                    "from pathlib import Path; print(Path('/proc/self/cgroup').read_text())",
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=5,
            )
            self.assertIn(lease.path.name, result.stdout)
        finally:
            lease.close()

    def test_refuses_untrusted_bubblewrap_executable(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "bwrap"
            fake.write_text("fake")
            with patch("delegraft.isolation.shutil.which", return_value=str(fake)):
                with self.assertRaises(IsolationUnavailable):
                    run_offline(Path(directory), ("/usr/bin/true",))

    def test_recorded_lease_is_inspectable_without_killing(self):
        import subprocess
        from delegraft.cgroups import CgroupLease, inspect_leases

        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            lease = CgroupLease.create(state)
            child = None
            try:
                empty = inspect_leases(state)
                self.assertEqual(len(empty), 1)
                self.assertEqual(empty[0]["status"], "empty")
                child = subprocess.Popen(["/usr/bin/sleep", "30"])
                (lease.path / "cgroup.procs").write_text(str(child.pid))
                observed = inspect_leases(state)
                self.assertEqual(observed[0]["status"], "populated")
                self.assertGreaterEqual(observed[0]["direct_process_count"], 1)
                self.assertIsNone(child.poll())
            finally:
                lease.close()
                if child is not None:
                    child.wait(timeout=5)
            self.assertEqual(inspect_leases(state), [])

    def test_lease_inspection_rejects_forged_marker(self):
        import json
        from delegraft.cgroups import inspect_leases

        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            ledger = state / "cgroup-leases"
            ledger.mkdir(mode=0o700)
            identifier = "a" * 32
            (ledger / (identifier + ".json")).write_text(
                json.dumps(
                    {
                        "id": identifier,
                        "path": "/tmp/delegraft-" + identifier,
                        "inode": 0,
                    }
                )
            )
            self.assertEqual(
                inspect_leases(state), [{"id": identifier, "status": "invalid"}]
            )

    def test_lease_inspection_refuses_symlink_marker(self):
        from delegraft.cgroups import inspect_leases

        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            ledger = state / "cgroup-leases"
            ledger.mkdir(mode=0o700)
            target = state / "control"
            target.write_text("control")
            identifier = "b" * 32
            (ledger / (identifier + ".json")).symlink_to(target)
            self.assertEqual(
                inspect_leases(state), [{"id": identifier, "status": "invalid"}]
            )
            self.assertEqual(target.read_text(), "control")

    def test_lease_refuses_changed_identity(self):
        from delegraft.cgroups import CgroupLease, CgroupUnavailable

        lease = CgroupLease.create()
        original = lease.group_inode
        try:
            lease.group_inode = original + 1
            with self.assertRaises(CgroupUnavailable):
                lease.close()
            self.assertTrue(lease.path.exists())
        finally:
            lease.group_inode = original
            lease.close()

    def test_doctor_reports_lease_without_modifying_it(self):
        import contextlib
        import io
        import json
        from unittest.mock import patch
        from delegraft.cli import main
        from delegraft.cgroups import CgroupLease

        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            lease = CgroupLease.create(state)
            try:
                output = io.StringIO()
                with (
                    patch(
                        "sys.argv",
                        [
                            "delegraft",
                            "doctor",
                            "--json",
                            "--state-dir",
                            str(state),
                            "--opencode",
                            "/usr/bin/true",
                        ],
                    ),
                    contextlib.redirect_stdout(output),
                ):
                    main()
                self.assertEqual(
                    json.loads(output.getvalue())["cgroup_leases"][0]["status"], "empty"
                )
                self.assertTrue(lease.path.exists())
            finally:
                lease.close()

    def test_offline_verifier_blocks_untrusted_code_file_and_network_writes(self):
        from delegraft.isolation import verify_offline

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            outside = root / "external"
            outside.write_text("safe")
            verifier = root / "verify.py"
            verifier.write_text("""import pathlib, runpy
runpy.run_path('/workspace/untrusted.py')
print('verifier-finished')
""")
            (workspace / "untrusted.py").write_text(
                """import pathlib, socket
for target in ['/trusted/verifier.py', '/workspace/changed', %r]:
    try:
        pathlib.Path(target).write_text('tampered')
        raise RuntimeError('unexpected write access: ' + target)
    except OSError:
        pass
s = socket.socket(); s.settimeout(.5)
assert s.connect_ex(('1.1.1.1', 53)) != 0
"""
                % str(outside)
            )
            result = verify_offline(workspace, verifier, timeout=5)
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertIn(b"verifier-finished", result.output)
            self.assertEqual(outside.read_text(), "safe")
            self.assertFalse((workspace / "changed").exists())
            self.assertIn("runpy.run_path", verifier.read_text())

    def test_offline_verifier_refuses_workspace_and_symlink(self):
        from delegraft.isolation import verify_offline

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            inside = workspace / "verify.py"
            inside.write_text("pass")
            outside = root / "verify.py"
            outside.write_text("pass")
            link = root / "link.py"
            link.symlink_to(outside)
            for verifier in (inside, link):
                with self.assertRaises(ValueError):
                    verify_offline(workspace, verifier)

    def test_blackbox_controller_rejects_fake_report_and_checks_output(self):
        from delegraft.verification import verify_blackbox

        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            program = workspace / "program.py"
            program.write_text("import sys\nprint(int(sys.argv[1]) * 2)\n")
            good = verify_blackbox(
                workspace, "program.py", ((("3",), b"6\n"), (("4",), b"8\n"))
            )
            self.assertEqual(good.exit_code, 0)
            program.write_text('print(\'{\\"status\\":\\"passed\\"}\')\n')
            fake = verify_blackbox(workspace, "program.py", ((("3",), b"6\n"),))
            self.assertEqual(fake.exit_code, 1)
            self.assertNotIn(b"status", fake.output)
            with self.assertRaises(ValueError):
                verify_blackbox(workspace, "../outside.py", (((), b""),))

    def test_blackbox_controller_blocks_external_effects(self):
        import time
        from delegraft.verification import verify_blackbox

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            outside = root / "outside"
            outside.write_text("safe")
            program = workspace / "program.py"
            program.write_text(
                """import os, pathlib, socket, time
try:
    pathlib.Path(%r).write_text('tamper')
except OSError:
    pass
try:
    pathlib.Path('/workspace/changed').write_text('tamper')
except OSError:
    pass
s = socket.socket(); s.settimeout(.2)
assert s.connect_ex(('1.1.1.1', 53)) != 0
pid = os.fork()
if pid == 0:
    os.setsid(); time.sleep(.6)
    pathlib.Path('/workspace/child').write_text('tamper')
else:
    print('ok')
"""
                % str(outside)
            )
            result = verify_blackbox(
                workspace, "program.py", (((), b"ok\n"),), timeout=3
            )
            self.assertEqual(result.exit_code, 0, result.output)
            time.sleep(0.8)
            self.assertEqual(outside.read_text(), "safe")
            self.assertFalse((workspace / "changed").exists())
            self.assertFalse((workspace / "child").exists())
