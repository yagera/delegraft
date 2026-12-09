"""Create task worktrees; a worktree is not a security sandbox."""

from dataclasses import dataclass
from pathlib import Path
import os
import subprocess
import uuid


class WorkspaceError(Exception):
    """The repository or requested workspace is invalid."""


def _git(repo: Path, *args: str) -> bytes:
    env = dict(
        os.environ,
        GIT_TERMINAL_PROMPT="0",
        GIT_PAGER="cat",
        PAGER="cat",
    )
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        check=False,
        timeout=30,
    )
    if result.returncode:
        raise WorkspaceError(
            "Git operation failed: " + result.stderr.decode(errors="replace")[:1000]
        )
    return result.stdout


@dataclass(frozen=True)
class Workspace:
    path: Path
    base_commit: str


def create_workspace(repo: Path, root: Path) -> Workspace:
    repo = repo.resolve(strict=True)
    root = root.resolve(strict=True)
    if not repo.is_dir() or not root.is_dir():
        raise WorkspaceError("Repository and workspace root must be directories")
    if root == repo or repo in root.parents:
        raise WorkspaceError("Workspace root must be outside the repository")
    base = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    if _git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise WorkspaceError("Repository has uncommitted changes")
    target = root / ("delegraft-" + uuid.uuid4().hex)
    _git(repo, "worktree", "add", "--detach", "--", str(target), base)
    return Workspace(target, base)


def changes(
    workspace: Workspace, max_bytes: int = 1024 * 1024
) -> tuple[bytes, list[str]]:
    """Return tracked and regular untracked diffs and changed paths."""
    diff = _git(
        workspace.path, "diff", "--no-ext-diff", "--binary", workspace.base_commit, "--"
    )
    if len(diff) > max_bytes:
        raise WorkspaceError("Diff exceeds size limit")
    # --no-renames ensures the paths of both sides are represented.
    raw = _git(
        workspace.path,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--no-renames",
    )
    if len(raw) > max_bytes:
        raise WorkspaceError("Status exceeds size limit")
    names = [
        entry[3:].decode("utf-8", "surrogateescape")
        for entry in raw.split(b"\0")
        if entry
    ]
    for entry in raw.split(b"\0"):
        if not entry.startswith(b"?? "):
            continue
        name = entry[3:].decode("utf-8", "surrogateescape")
        candidate = workspace.path / name
        if (
            candidate.is_symlink()
            or not candidate.is_file()
            or workspace.path.resolve() not in candidate.resolve().parents
            or candidate.stat().st_size > max_bytes
        ):
            raise WorkspaceError("Untracked path is unsafe or too large")
        result = subprocess.run(
            [
                "git",
                "-C",
                str(workspace.path),
                "diff",
                "--no-index",
                "--no-ext-diff",
                "--binary",
                "--",
                "/dev/null",
                name,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        if result.returncode not in (0, 1):
            raise WorkspaceError("Cannot collect untracked diff")
        diff += result.stdout
        if len(diff) > max_bytes:
            raise WorkspaceError("Diff exceeds size limit")
    return diff, names


def remove_workspace(repo: Path, root: Path, workspace: Workspace) -> None:
    """Remove a registered, clean Delegraft worktree, preserving any changes."""
    import re

    candidate = workspace.path
    if candidate.is_symlink() or not candidate.is_dir():
        raise WorkspaceError("Workspace must be an existing directory")
    resolved_root = root.resolve(strict=True)
    resolved = candidate.resolve(strict=True)
    if os.path.normcase(str(resolved.parent)) != os.path.normcase(
        str(resolved_root)
    ) or not re.fullmatch(r"delegraft-[0-9a-f]{32}", resolved.name):
        raise WorkspaceError("Workspace is not a Delegraft-managed directory")
    registered = _git(repo, "worktree", "list", "--porcelain", "-z").split(b"\0")
    target = os.path.normcase(str(resolved))
    paths = []
    for entry in registered:
        if entry.startswith(b"worktree "):
            paths.append(os.path.normcase(str(Path(os.fsdecode(entry[9:])).resolve())))
    if target not in paths:
        raise WorkspaceError("Workspace is not registered with the repository")
    if _git(
        resolved, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored"
    ):
        raise WorkspaceError("Workspace contains changes or ignored files")
    _git(repo, "worktree", "remove", "--", str(resolved))
