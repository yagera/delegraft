"""Advisory process ownership for task execution and recovery on one host."""
import fcntl
import os
from pathlib import Path


class OwnershipError(Exception):
    """Another process owns the execution lock."""


class OwnerLock:
    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None

    def acquire(self):
        if self.fd is not None:
            raise OwnershipError('Lock already held')
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(fd)
            raise OwnershipError('Execution is owned by another process') from exc
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *args):
        self.close()
