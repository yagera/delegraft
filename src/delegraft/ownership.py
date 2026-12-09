"""Advisory process ownership for task execution and recovery on one host."""

from pathlib import Path

from delegraft.platform.filelock import create_file_lock


class OwnershipError(Exception):
    """Another process owns the execution lock."""


class OwnerLock:
    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None
        self._backend = None

    def acquire(self):
        if self._backend is not None:
            raise OwnershipError("Lock already held")
        backend = create_file_lock(self.path)
        try:
            backend.acquire()
        except BlockingIOError as exc:
            backend.close()
            raise OwnershipError("Execution is owned by another process") from exc
        except BaseException:
            backend.close()
            raise
        self._backend = backend
        self.fd = getattr(backend, "fd", None)

    def close(self):
        if self._backend is not None:
            self._backend.close()
            self._backend = None
            self.fd = None

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *args):
        self.close()
