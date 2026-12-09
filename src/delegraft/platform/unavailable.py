"""Fail-closed containment backend for platforms without an implemented lease."""

from pathlib import Path

from delegraft.platform.contracts import ContainmentBackend, PlatformSecurityError


class UnavailableContainment(ContainmentBackend):
    name = "unsupported"

    def available(self) -> bool:
        return False

    def create(self, state_dir: Path | None = None):
        raise PlatformSecurityError(
            "Process containment is unavailable on this platform"
        )

    def recover(self, state_dir: Path) -> list[dict]:
        return []


class UnavailableSandbox:
    name = "unsupported"

    def available(self) -> bool:
        return False

    def run(self, workspace, argv, timeout, *, state_dir, readonly_workspace):
        raise PlatformSecurityError("Sandbox execution is unavailable on this platform")
