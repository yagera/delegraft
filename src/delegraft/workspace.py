"""Create task worktrees; a worktree is not a security sandbox."""
from dataclasses import dataclass
from pathlib import Path
import subprocess
import uuid


class WorkspaceError(Exception):
    """The repository or requested workspace is invalid."""


def _git(repo: Path, *args: str) -> bytes:
    result = subprocess.run(['git', '-C', str(repo), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=False, timeout=30)
    if result.returncode:
        raise WorkspaceError('Git operation failed: ' + result.stderr.decode(errors='replace')[:1000])
    return result.stdout


@dataclass(frozen=True)
class Workspace:
    path: Path
    base_commit: str


def create_workspace(repo: Path, root: Path) -> Workspace:
    repo = repo.resolve(strict=True)
    root = root.resolve(strict=True)
    if not repo.is_dir() or not root.is_dir():
        raise WorkspaceError('Repository and workspace root must be directories')
    if root == repo or repo in root.parents:
        raise WorkspaceError('Workspace root must be outside the repository')
    base = _git(repo, 'rev-parse', '--verify', 'HEAD^{commit}').decode().strip()
    if _git(repo, 'status', '--porcelain=v1', '-z', '--untracked-files=all'):
        raise WorkspaceError('Repository has uncommitted changes')
    target = root / ('delegraft-' + uuid.uuid4().hex)
    _git(repo, 'worktree', 'add', '--detach', '--', str(target), base)
    return Workspace(target, base)


def changes(workspace: Workspace, max_bytes: int = 1024 * 1024) -> tuple[bytes, list[str]]:
    """Return tracked diff and changed paths; untracked contents are not in the diff."""
    diff = _git(workspace.path, 'diff', '--no-ext-diff', '--binary', workspace.base_commit, '--')
    if len(diff) > max_bytes:
        raise WorkspaceError('Diff exceeds size limit')
    # --no-renames ensures the paths of both sides are represented.
    raw = _git(workspace.path, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames')
    if len(raw) > max_bytes:
        raise WorkspaceError('Status exceeds size limit')
    names = [entry[3:].decode('utf-8', 'surrogateescape') for entry in raw.split(b'\0') if entry]
    return diff, names
