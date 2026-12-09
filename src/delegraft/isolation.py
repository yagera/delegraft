"""Experimental Linux-only, offline execution. Not an authenticated agent backend."""
import shutil
import sys
from pathlib import Path

from delegraft.verification import VerificationResult, verify
from delegraft.cgroups import CgroupLease, CgroupUnavailable


class IsolationUnavailable(Exception):
    """The offline isolation prerequisites are not available."""


def run_offline(workspace: Path, argv: tuple[str, ...], timeout: float = 30, *, state_dir: Path | None = None) -> VerificationResult:
    """Run a system executable in an isolated offline mount and PID namespace.

    This is not a provider-authenticated execution mode and does not implement
    policy for external network access, resource quotas or credential transfer.
    It requires a delegated cgroup v2 and fails closed if one is unavailable.
    """
    return _run_offline(workspace, argv, timeout, state_dir=state_dir)


def verify_offline(workspace: Path, verifier: Path, timeout: float = 30, *, state_dir: Path | None = None) -> VerificationResult:
    """Run a trusted Python verifier and untrusted code with read-only mounts and no network.

    Experimental isolation primitive: a verifier importing hostile code in the
    same interpreter cannot guarantee the integrity of its own assertions.
    """
    if verifier.is_symlink():
        raise ValueError('Verifier must not be a symlink')
    verifier = verifier.resolve(strict=True)
    root = workspace.resolve(strict=True)
    if not verifier.is_file() or verifier == root or root in verifier.parents:
        raise ValueError('Verifier must be a regular file outside the workspace')
    return _run_offline(root, ('/usr/bin/python3', '-I', '-S', '/trusted/verifier.py'),
                        timeout, state_dir=state_dir, verifier=verifier)


def _run_offline(workspace: Path, argv: tuple[str, ...], timeout: float, *,
                 state_dir: Path | None, verifier: Path | None = None,
                 readonly_workspace: bool = False) -> VerificationResult:
    if not sys.platform.startswith('linux'):
        raise IsolationUnavailable('The offline sandbox is Linux-only')
    bwrap = shutil.which('bwrap')
    if bwrap is None:
        raise IsolationUnavailable('bubblewrap is unavailable')
    resolved_bwrap = Path(bwrap).resolve(strict=True)
    if Path('/usr') not in resolved_bwrap.parents:
        raise IsolationUnavailable('bubblewrap must resolve under /usr')
    bwrap = str(resolved_bwrap)
    workspace = workspace.resolve(strict=True)
    if not workspace.is_dir() or not argv or not Path(argv[0]).is_absolute():
        raise ValueError('Existing workspace and absolute executable are required')
    executable = Path(argv[0]).resolve(strict=True)
    if Path('/usr') not in executable.parents:
        raise ValueError('Only executables under /usr are available')
    mounts = []
    for directory in ('/usr', '/lib', '/lib64'):
        if Path(directory).exists():
            mounts.extend(('--ro-bind', directory, directory))
    workspace_mount = ('--ro-bind' if verifier is not None or readonly_workspace else '--bind', str(workspace), '/workspace')
    verifier_mount = () if verifier is None else ('--dir', '/trusted', '--ro-bind', str(verifier), '/trusted/verifier.py')
    command = (bwrap, '--unshare-all', '--die-with-parent', '--new-session',
               *mounts, '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
               '--tmpfs', '/home', *workspace_mount, *verifier_mount, '--chdir', '/workspace',
               '--clearenv', '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin:/bin',
               '--', *argv)
    try:
        lease = CgroupLease.create(state_dir)
    except CgroupUnavailable as exc:
        raise IsolationUnavailable('An owned cgroup v2 lease is required') from exc
    try:
        launcher = Path(__file__).with_name('_cgroup_exec.py')
        return verify(workspace, ('/usr/bin/python3', '-I', '-S', str(launcher), str(lease.path), *command), timeout=timeout)
    finally:
        lease.close()
