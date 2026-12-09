"""Backend selection by capability, not scattered OS checks."""

import os
import sys
from functools import lru_cache

from delegraft.platform.capabilities import PlatformCapabilities, detect_capabilities
from delegraft.platform.contracts import ContainmentBackend
from delegraft.platform.executables import ExecutableDiscovery
from delegraft.platform.filesystem import (
    PosixFilesystemSecurity,
    WindowsFilesystemSecurity,
)
from delegraft.platform.ipc import UnsupportedLocalIPC, UnixSocketIPC
from delegraft.platform.paths import PlatformPaths
from delegraft.platform.process import NativeProcessController
from delegraft.platform.unavailable import UnavailableContainment, UnavailableSandbox


@lru_cache(maxsize=1)
def get_capabilities() -> PlatformCapabilities:
    return detect_capabilities()


def get_paths() -> PlatformPaths:
    return PlatformPaths.current()


def get_executables() -> ExecutableDiscovery:
    return ExecutableDiscovery()


def get_file_security():
    if os.name == "nt":
        return WindowsFilesystemSecurity()
    return PosixFilesystemSecurity()


def get_process_controller() -> NativeProcessController:
    return NativeProcessController()


def get_local_ipc():
    if os.name == "nt":
        return UnsupportedLocalIPC()
    return UnixSocketIPC()


def get_containment_backend() -> ContainmentBackend:
    capabilities = get_capabilities()
    if (
        sys.platform.startswith("linux")
        and capabilities.process_containment == "cgroup-v2"
    ):
        from delegraft.platform.linux.containment import LinuxCgroupBackend

        return LinuxCgroupBackend()
    return UnavailableContainment()


def get_sandbox_backend():
    capabilities = get_capabilities()
    if sys.platform.startswith("linux") and capabilities.sandbox == "bubblewrap":
        from delegraft.platform.linux.sandbox import LinuxBubblewrapSandbox

        return LinuxBubblewrapSandbox()
    return UnavailableSandbox()
