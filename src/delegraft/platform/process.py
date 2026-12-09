"""Portable process-tree termination and process-group launch options."""

import os
import signal
import subprocess


class NativeProcessController:
    def popen_kwargs(self) -> dict:
        if os.name == "nt":
            return {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)}
        return {"start_new_session": True}

    def terminate(self, pid: int, *, force: bool = False) -> None:
        if os.name == "nt":
            args = ["taskkill", "/PID", str(pid), "/T"]
            if force:
                args.append("/F")
            try:
                subprocess.run(
                    args,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                    check=False,
                )
            except (OSError, subprocess.SubprocessError):
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass
            return
        sig = signal.SIGKILL if force else signal.SIGTERM
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:
            pass

    def alive(self, pid: int) -> bool:
        if pid <= 0:
            return False
        if os.name == "nt":
            try:
                result = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=5,
                )
                return str(pid) in result.stdout
            except (OSError, subprocess.SubprocessError):
                return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
