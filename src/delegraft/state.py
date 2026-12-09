"""Private state-directory and file hardening.

The state directory stores task metadata, provider session handles and usage
observations. It is not a general-purpose data store. This module deliberately
fails closed when ownership, permissions or path integrity cannot be verified.
"""

import os
import stat
from pathlib import Path


class StateSecurityError(ValueError):
    """The state directory or one of its files is unsafe."""


def _absolute(path: Path) -> Path:
    path = path.expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def _check_directory(path: Path, *, create: bool) -> Path:
    path = _absolute(path)
    if path.is_symlink():
        raise StateSecurityError("State directory must not be a symlink")
    if not path.exists():
        if not create:
            raise StateSecurityError("State directory does not exist")
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise StateSecurityError("State path must be a directory")
    if info.st_uid != os.geteuid():
        raise StateSecurityError("State directory must be owned by this user")
    if info.st_mode & 0o077:
        raise StateSecurityError(
            "State directory must not be group or world accessible"
        )
    return path


def prepare_state_directory(path: Path, *, create: bool = True) -> Path:
    """Validate and optionally create a private, owned state directory."""
    return _check_directory(path, create=create)


def secure_state_file(path: Path, *, mode: int = 0o600) -> None:
    """Ensure a regular state file is owned by the current user and private.

    Existing symlinks are rejected rather than followed. ``chmod`` is applied
    without changing the process umask.
    """
    if path.is_symlink():
        raise StateSecurityError("State file must not be a symlink")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISREG(info.st_mode):
        raise StateSecurityError("State file must be a regular file")
    if info.st_uid != os.geteuid():
        raise StateSecurityError("State file must be owned by this user")
    os.chmod(path, mode, follow_symlinks=False)


def prepare_database(state_dir: Path) -> Path:
    """Create or validate the task database path before SQLite opens it."""
    state_dir = prepare_state_directory(state_dir)
    database = state_dir / "tasks.sqlite3"
    if database.is_symlink():
        raise StateSecurityError("Database must not be a symlink")
    if not database.exists():
        descriptor = os.open(
            database, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600
        )
        os.close(descriptor)
    secure_state_file(database)
    return database


def secure_state_files(state_dir: Path) -> None:
    """Harden SQLite, WAL and shared-memory files after SQLite has opened them."""
    state_dir = prepare_state_directory(state_dir, create=False)
    for name in ("tasks.sqlite3", "tasks.sqlite3-wal", "tasks.sqlite3-shm"):
        secure_state_file(state_dir / name)
