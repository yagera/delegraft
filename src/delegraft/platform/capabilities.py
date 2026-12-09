"""Capability detection for the current host.

Detection is read-only. It must never create a cgroup, start a sandbox or claim
a security guarantee that has not been probed by the relevant backend.
"""

import os
import platform as stdlib_platform
import shutil
import socket
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class PlatformCapabilities:
    system: str
    release: str
    machine: str
    architecture: str
    python: str
    filesystem_security: str
    process_containment: str
    sandbox: str
    network_isolation: str
    local_ipc: str
    credential_storage: str
    secure_state_storage: str
    protected_verification: bool
    crash_recovery: bool
    detected: tuple[str, ...] = ()
    available: tuple[str, ...] = ()
    runtime_verified: tuple[str, ...] = ()
    unsupported: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return asdict(self)


def _architecture(machine: str) -> str:
    value = machine.lower()
    if value in {"x86_64", "amd64"}:
        return "x86_64"
    if value in {"aarch64", "arm64"}:
        return "arm64"
    if value in {"i386", "i686", "x86"}:
        return "x86"
    return value or "unknown"


def _linux_cgroup_v2() -> bool:
    if not sys.platform.startswith("linux"):
        return False
    try:
        entries = Path("/proc/self/cgroup").read_text(encoding="ascii").splitlines()
        relative = next(line[3:] for line in entries if line.startswith("0::/"))
        current = (Path("/sys/fs/cgroup") / relative.lstrip("/")).resolve(strict=True)
    except (OSError, StopIteration, UnicodeError):
        return False
    return (current / "cgroup.controllers").exists() and (
        current / "cgroup.kill"
    ).exists()


def detect_capabilities() -> PlatformCapabilities:
    system = stdlib_platform.system()
    machine = stdlib_platform.machine()
    linux = sys.platform.startswith("linux")
    darwin = sys.platform == "darwin"
    windows = os.name == "nt"
    bwrap = shutil.which("bwrap") if linux else None
    cgroup = _linux_cgroup_v2()
    notes = []
    if windows:
        notes.append("Windows ACL and Job Object backends are not verified yet.")
    if darwin:
        notes.append(
            "macOS sandbox and Virtualization.framework backends are not implemented."
        )
    if linux and not bwrap:
        notes.append(
            "bubblewrap is not installed; protected verification is unavailable."
        )
    if linux and not cgroup:
        notes.append(
            "No delegated cgroup v2 lease is available; worker containment fails closed."
        )
    return PlatformCapabilities(
        system=system,
        release=stdlib_platform.release(),
        machine=machine,
        architecture=_architecture(machine),
        python=sys.version.split()[0],
        filesystem_security="posix-mode" if not windows else "windows-acl-partial",
        process_containment="cgroup-v2" if cgroup else "unsupported",
        sandbox="bubblewrap" if bwrap else "unsupported",
        network_isolation="bubblewrap-offline" if bwrap else "unsupported",
        local_ipc="unix-socket"
        if (not windows and hasattr(socket, "AF_UNIX"))
        else "unsupported",
        credential_storage="file-permissions"
        if not windows
        else "windows-credential-manager-planned",
        secure_state_storage="posix-mode" if not windows else "windows-acl-partial",
        # Read-only detection is not a security guarantee. Runtime probes
        # must populate runtime_verified explicitly.
        protected_verification=False,
        crash_recovery=False,
        detected=tuple(
            name
            for name, present in (
                ("bubblewrap", bool(bwrap)),
                ("cgroup-v2", bool(cgroup)),
                ("unix-socket", hasattr(socket, "AF_UNIX")),
                ("windows-acl", windows),
            )
            if present
        ),
        available=tuple(
            name
            for name, present in (
                ("bubblewrap", bool(bwrap)),
                ("cgroup-v2", bool(cgroup)),
                ("unix-socket", not windows and hasattr(socket, "AF_UNIX")),
                ("windows-acl", windows),
            )
            if present
        ),
        runtime_verified=(),
        unsupported=tuple(
            name
            for name, unsupported in (
                ("bubblewrap", not bool(bwrap)),
                ("cgroup-v2", not bool(cgroup)),
                ("unix-socket", windows),
                ("windows-acl", not windows),
            )
            if unsupported
        ),
        notes=tuple(notes),
    )
