"""Platform-neutral contracts used by the Delegraft core.

Only mechanisms that are actually selected through ``factory.py`` live here.
Linux cgroups, bubblewrap, POSIX file locks and Windows ACLs are implementation
details behind these contracts.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class PlatformSecurityError(ValueError):
    """A platform security prerequisite is unavailable or was violated."""


class ContainmentLease(Protocol):
    path: Path

    def close(self) -> None: ...


class ContainmentBackend(Protocol):
    name: str

    def available(self) -> bool: ...

    def create(self, state_dir: Path | None = None) -> ContainmentLease: ...

    def recover(self, state_dir: Path) -> list[dict]: ...


class FileLock(Protocol):
    def acquire(self) -> None: ...

    def close(self) -> None: ...


class FilesystemSecurity(Protocol):
    def prepare_directory(self, path: Path, *, create: bool) -> Path: ...

    def check_directory(self, path: Path) -> Path: ...

    def secure_file(self, path: Path) -> None: ...

    def private_regular_file(self, path: Path) -> bool: ...


class LocalIPC(Protocol):
    name: str

    def available(self) -> bool: ...


@dataclass(frozen=True)
class SandboxResult:
    argv: tuple[str, ...]
    exit_code: int | None
    output: bytes
    truncated: bool
    duration_seconds: float
    timed_out: bool


class SandboxBackend(Protocol):
    name: str

    def available(self) -> bool: ...

    def run(
        self,
        workspace: Path,
        argv: tuple[str, ...],
        timeout: float,
        *,
        state_dir: Path | None,
        readonly_workspace: bool,
    ) -> SandboxResult: ...


class NetworkIsolationBackend(Protocol):
    name: str

    def available(self) -> bool: ...


@dataclass(frozen=True)
class PlatformInfo:
    system: str
    release: str
    machine: str
    python: str
