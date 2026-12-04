import json
import shutil
import tempfile
import unittest
from pathlib import Path
from delegraft.isolation import IsolationUnavailable, run_offline


@unittest.skipUnless(shutil.which('bwrap') and Path('/usr/bin/python3').exists(), 'bubblewrap and system Python required')
class IsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory:
            try:
                probe = run_offline(Path(directory), ('/usr/bin/true',), timeout=5)
            except IsolationUnavailable as exc:
                raise unittest.SkipTest(str(exc)) from exc
            if probe.exit_code != 0:
                raise unittest.SkipTest('Required bubblewrap namespaces are unavailable')

    def test_workspace_visible_and_external_file_and_network_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / 'workspace'
            workspace.mkdir()
            (workspace / 'inside').write_text('inside')
            outside = root / 'verifier'
            outside.write_text('safe')
            (workspace / 'escape').symlink_to(outside)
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
            result = run_offline(workspace, ('/usr/bin/python3', '-c', code), timeout=5)
            self.assertEqual(result.exit_code, 0, result.output)
            data = json.loads(result.output)
            self.assertEqual(data, {'inside': True, 'outside_read': False, 'outside_write': False, 'symlink_read': False, 'network': False})
            self.assertEqual(outside.read_text(), 'safe')

    def test_refuses_non_system_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'worker'
            executable.write_text('not executable')
            with self.assertRaises(ValueError):
                run_offline(Path(directory), (str(executable),))

    def test_detached_namespace_child_does_not_survive_timeout(self):
        import time
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            code = ("import os,time,pathlib; "
                    "pid=os.fork(); "
                    "(os.setsid(),time.sleep(1.5),pathlib.Path('/workspace/escaped').write_text('bad')) if pid==0 else time.sleep(10)")
            result = run_offline(workspace, ('/usr/bin/python3', '-c', code), timeout=.3)
            self.assertTrue(result.timed_out)
            time.sleep(1.7)
            self.assertFalse((workspace / 'escaped').exists())

    def test_cgroup_failure_is_fail_closed(self):
        from unittest.mock import patch
        from delegraft.cgroups import CgroupUnavailable
        with tempfile.TemporaryDirectory() as directory:
            with patch('delegraft.isolation.CgroupLease.create', side_effect=CgroupUnavailable('unavailable')):
                with self.assertRaises(IsolationUnavailable):
                    run_offline(Path(directory), ('/usr/bin/true',))

    def test_launcher_enters_group_before_exec(self):
        import subprocess
        import sys
        import delegraft._cgroup_exec as launcher
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            group = root / 'group'
            group.mkdir()
            (group / 'cgroup.procs').write_text('')
            code = "import os,pathlib,sys; print(pathlib.Path(sys.argv[1]).read_text() == str(os.getpid()))"
            result = subprocess.run([sys.executable, '-I', '-S', launcher.__file__, str(group),
                                     sys.executable, '-I', '-S', '-c', code, str(group / 'cgroup.procs')],
                                    check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
            self.assertEqual(result.stdout.strip(), 'True')

    def test_real_child_is_inside_lease_before_execution(self):
        import subprocess
        import sys
        import delegraft._cgroup_exec as launcher
        from delegraft.cgroups import CgroupLease
        lease = CgroupLease.create()
        try:
            result = subprocess.run([sys.executable, '-I', '-S', launcher.__file__, str(lease.path),
                                     '/usr/bin/python3', '-I', '-S', '-c',
                                     "from pathlib import Path; print(Path('/proc/self/cgroup').read_text())"],
                                    check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
            self.assertIn(lease.path.name, result.stdout)
        finally:
            lease.close()

    def test_refuses_untrusted_bubblewrap_executable(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / 'bwrap'
            fake.write_text('fake')
            with patch('delegraft.isolation.shutil.which', return_value=str(fake)):
                with self.assertRaises(IsolationUnavailable):
                    run_offline(Path(directory), ('/usr/bin/true',))
