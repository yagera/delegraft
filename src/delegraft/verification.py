"""Run explicit, trusted verification commands; never parse commands from agent output."""
import os
import signal
import subprocess
import tempfile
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
    # The temporary file avoids accumulating arbitrary subprocess output in memory.
    # Disk usage is not bounded yet; callers must trust their verification commands.
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen(argv, cwd=workspace, stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        output.seek(0)
        data = output.read(max_output + 1)
    return VerificationResult(argv, None if timed_out else proc.returncode, data[:max_output],
                              len(data) > max_output, time.monotonic() - start, timed_out)
