"""Portable exclusive file-lock backend."""

import os
import stat
from pathlib import Path


class PosixFileLock:
    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None

    def acquire(self) -> None:
        import fcntl

        flags = os.O_CREAT | os.O_RDWR | os.O_CLOEXEC
        flags |= getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.path, flags, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            raise
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


class WindowsFileLock:
    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None

    def acquire(self) -> None:
        import msvcrt

        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOINHERIT", 0)
        fd = os.open(self.path, flags, 0o600)
        try:
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)  # type: ignore[attr-defined]
        except OSError as exc:
            os.close(fd)
            if exc.errno in {13, 36}:
                raise BlockingIOError("Execution is owned by another process") from exc
            raise
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd

    def close(self) -> None:
        if self.fd is not None:
            import msvcrt

            try:
                os.lseek(self.fd, 0, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)  # type: ignore[attr-defined]
            finally:
                os.close(self.fd)
                self.fd = None


def create_file_lock(path: Path):
    if os.name == "nt":
        return WindowsFileLock(path)
    return PosixFileLock(path)


class FileSecurityInfo:
    """Small helper for platform-neutral ownership checks in tests/doctor."""

    @staticmethod
    def is_private_directory(path: Path) -> bool:
        if os.name == "nt":
            return path.is_dir() and not path.is_symlink()
        info = path.lstat()
        return (
            stat.S_ISDIR(info.st_mode)
            and info.st_uid == os.geteuid()
            and not info.st_mode & 0o077
        )
