"""Conservative application of an independently verified, accepted patch."""
import hashlib
import subprocess
from pathlib import Path

from delegraft.core import State
from delegraft.workspace import Workspace, WorkspaceError, _git, changes
from delegraft.security import require_no_known_secrets


def _validate_paths(project: Path, workspace: Path, names: list[str]) -> None:
    if project.is_symlink() or workspace.is_symlink():
        raise ValueError('Symlinked project or workspace is not supported')
    for name in names:
        item = Path(name)
        if item.is_absolute() or not item.parts or any(part in ('..', '.git') for part in item.parts):
            raise ValueError('Unsafe changed path')
        for root in (project, workspace):
            current = root
            for part in item.parts:
                current = current / part
                if current.is_symlink():
                    raise ValueError('Changed paths may not contain symlinks')


def preview(store, task_id: str, project: Path) -> tuple[bytes, str]:
    if store.state(task_id) != State.ACCEPTED:
        raise ValueError('Only accepted tasks can be applied')
    row = store.connection.execute('SELECT workspace,base,accepted_digest FROM task_details WHERE task_id=?', (task_id,)).fetchone()
    if row is None or not row[2]:
        raise ValueError('Accepted integrity record unavailable')
    workspace = Workspace(Path(row[0]), row[1])
    project = project.resolve(strict=True)
    workspace_common = _git(workspace.path, 'rev-parse', '--path-format=absolute', '--git-common-dir').strip()
    project_common = _git(project, 'rev-parse', '--path-format=absolute', '--git-common-dir').strip()
    if workspace_common != project_common:
        raise ValueError('Project does not own the accepted workspace')
    if _git(project, 'rev-parse', '--verify', 'HEAD^{commit}').decode().strip() != workspace.base_commit:
        raise ValueError('Project HEAD differs from the task base')
    if _git(project, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignored'):
        raise ValueError('Project has changes, untracked or ignored files')
    patch, names = changes(workspace)
    _validate_paths(project, workspace.path, names)
    require_no_known_secrets(patch)
    digest = hashlib.sha256(patch).hexdigest()
    if digest != row[2] or not patch:
        raise ValueError('Accepted changes differ or are empty')
    checked = subprocess.run(['git', '-C', str(project), 'apply', '--check', '--binary', '-'],
                             input=patch, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if checked.returncode:
        raise ValueError('Patch cannot be applied cleanly')
    return patch, digest


def apply(store, task_id: str, project: Path, confirmed_digest: str) -> str:
    patch, digest = preview(store, task_id, project)
    if confirmed_digest != digest:
        raise ValueError('Confirmation digest does not match the reviewed patch')
    applied = subprocess.run(['git', '-C', str(project), 'apply', '--binary', '-'],
                             input=patch, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if applied.returncode:
        raise WorkspaceError('Git could not apply the patch')
    return digest


def rollback(store, task_id: str, project: Path, confirmed_digest: str) -> str:
    """Reverse exactly the accepted patch only when no other changes are present."""
    if store.state(task_id) != State.ACCEPTED:
        raise ValueError('Only accepted tasks can be rolled back')
    row = store.connection.execute('SELECT workspace,base,accepted_digest FROM task_details WHERE task_id=?', (task_id,)).fetchone()
    if row is None or not row[2] or confirmed_digest != row[2]:
        raise ValueError('Confirmation digest does not match the accepted patch')
    workspace = Workspace(Path(row[0]), row[1])
    project = project.resolve(strict=True)
    if _git(workspace.path, 'rev-parse', '--path-format=absolute', '--git-common-dir').strip() != _git(project, 'rev-parse', '--path-format=absolute', '--git-common-dir').strip():
        raise ValueError('Project does not own the accepted workspace')
    if _git(project, 'rev-parse', '--verify', 'HEAD^{commit}').decode().strip() != workspace.base_commit:
        raise ValueError('Project HEAD differs from the task base')
    if _git(project, 'diff', '--cached', '--name-only', '-z'):
        raise ValueError('Project contains staged changes')
    if _git(project, 'ls-files', '--others', '--ignored', '--exclude-standard', '-z'):
        raise ValueError('Project contains ignored files')
    patch, names = changes(workspace)
    _validate_paths(project, workspace.path, names)
    require_no_known_secrets(patch)
    target_patch, _ = changes(Workspace(project, workspace.base_commit))
    if hashlib.sha256(patch).hexdigest() != row[2] or hashlib.sha256(target_patch).hexdigest() != row[2]:
        raise ValueError('Workspace or project differs from the accepted patch')
    for extra in (['--check'], []):
        result = subprocess.run(['git', '-C', str(project), 'apply', '--reverse', '--binary', *extra, '-'],
                                input=patch, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        if result.returncode:
            raise ValueError('Patch cannot be safely reversed')
    return row[2]
