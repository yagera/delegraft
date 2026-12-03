"""Run explicit, trusted verification commands; never parse commands from agent output."""
import os
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class VerificationResult:
    argv: tuple[str, ...]
    exit_code: int | None
    output: bytes
    truncated: bool
    duration_seconds: float
    timed_out: bool


def verify(workspace: Path, argv: tuple[str, ...], timeout: float = 60,
           max_output: int = 65536) -> VerificationResult:
    if not workspace.is_dir() or not argv or not all(isinstance(a, str) and a for a in argv):
        raise ValueError('Valid workspace and command arguments required')
    if timeout <= 0 or max_output < 1:
        raise ValueError('Limits must be positive')
    start = time.monotonic()
    timed_out = False
    chunks = bytearray()
    truncated = False
    proc = subprocess.Popen(argv, cwd=workspace, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)

    def drain():
        nonlocal truncated
        assert proc.stdout is not None
        with proc.stdout:
            while chunk := proc.stdout.read(8192):
                available = max_output - len(chunks)
                chunks.extend(chunk[:max(available, 0)])
                if len(chunk) > available:
                    truncated = True

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
    # Descendants may retain the pipe; never wait indefinitely for them.
    reader.join(timeout=1)
    if reader.is_alive():
        truncated = True
    return VerificationResult(argv, None if timed_out else proc.returncode, bytes(chunks),
                              truncated, time.monotonic() - start, timed_out)
