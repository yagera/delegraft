"""Private state-directory and file hardening.

The state directory stores task metadata, provider session handles and usage
observations. Platform-specific ownership, ACL and reparse-point handling lives
behind the platform filesystem backend; this module fails closed.
"""

import os
from pathlib import Path

from delegraft.platform.contracts import PlatformSecurityError
from delegraft.platform.factory import get_file_security


class StateSecurityError(ValueError):
    """The state directory or one of its files is unsafe."""


def _absolute(path: Path) -> Path:
    path = path.expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def prepare_state_directory(path: Path, *, create: bool = True) -> Path:
    """Validate and optionally create a private, owned state directory."""
    try:
        return get_file_security().prepare_directory(_absolute(path), create=create)
    except PlatformSecurityError as exc:
        raise StateSecurityError(str(exc)) from exc


def secure_state_file(path: Path) -> None:
    try:
        get_file_security().secure_file(path)
    except PlatformSecurityError as exc:
        raise StateSecurityError(str(exc)) from exc


def prepare_database(state_dir: Path) -> Path:
    """Create or validate the task database path before SQLite opens it."""
    state_dir = prepare_state_directory(state_dir)
    database = state_dir / "tasks.sqlite3"
    if database.is_symlink():
        raise StateSecurityError("Database must not be a symlink")
    if not database.exists():
        flags = os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_BINARY", 0)
        descriptor = os.open(database, flags, 0o600)
        os.close(descriptor)
    secure_state_file(database)
    return database


def secure_state_files(state_dir: Path) -> None:
    """Harden SQLite, WAL and shared-memory files after SQLite has opened them."""
    state_dir = prepare_state_directory(state_dir, create=False)
    for name in ("tasks.sqlite3", "tasks.sqlite3-wal", "tasks.sqlite3-shm"):
        secure_state_file(state_dir / name)
