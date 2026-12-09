"""Local IPC capability backends."""

import os
import socket

from delegraft.platform.contracts import LocalIPC


class UnixSocketIPC(LocalIPC):
    name = "unix-socket"

    def available(self) -> bool:
        return os.name != "nt" and hasattr(socket, "AF_UNIX")


class UnsupportedLocalIPC(LocalIPC):
    name = "unsupported"

    def available(self) -> bool:
        return False
