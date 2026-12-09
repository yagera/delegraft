"""Linux cgroup v2 containment backend."""

import sys
from pathlib import Path

from delegraft.platform.contracts import (
    ContainmentBackend,
    ContainmentLease,
    PlatformSecurityError,
)


class LinuxCgroupBackend(ContainmentBackend):
    name = "linux-cgroup-v2"

    def available(self) -> bool:
        if not sys.platform.startswith("linux"):
            return False
        try:
            from delegraft.platform.capabilities import detect_capabilities

            return detect_capabilities().process_containment == "cgroup-v2"
        except Exception:
            return False

    def create(self, state_dir: Path | None = None) -> ContainmentLease:
        from delegraft.cgroups import CgroupLease, CgroupUnavailable

        try:
            return CgroupLease.create(state_dir)
        except CgroupUnavailable as exc:
            raise PlatformSecurityError("An owned cgroup v2 lease is required") from exc

    def recover(self, state_dir: Path) -> list[dict]:
        from delegraft.cgroups import recover_leases

        return recover_leases(state_dir)
