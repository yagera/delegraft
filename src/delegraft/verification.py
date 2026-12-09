"""Run explicit, trusted verification commands; never parse commands from agent output."""

import json
import stat
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from delegraft.platform.factory import get_process_controller


@dataclass(frozen=True)
class VerificationResult:
    argv: tuple[str, ...]
    exit_code: int | None
    output: bytes
    truncated: bool
    duration_seconds: float
    timed_out: bool


def verify(
    workspace: Path, argv: tuple[str, ...], timeout: float = 60, max_output: int = 65536
) -> VerificationResult:
    if (
        not workspace.is_dir()
        or not argv
        or not all(isinstance(a, str) and a for a in argv)
    ):
        raise ValueError("Valid workspace and command arguments required")
    if timeout <= 0 or max_output < 1:
        raise ValueError("Limits must be positive")
    start = time.monotonic()
    timed_out = False
    chunks = bytearray()
    truncated = False
    proc = subprocess.Popen(
        argv,
        cwd=workspace,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        **get_process_controller().popen_kwargs(),
    )

    def drain():
        nonlocal truncated
        assert proc.stdout is not None
        with proc.stdout:
            while chunk := proc.stdout.read(8192):
                available = max_output - len(chunks)
                chunks.extend(chunk[: max(available, 0)])
                if len(chunk) > available:
                    truncated = True

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        get_process_controller().terminate(proc.pid, force=True)
        proc.wait()
    # Descendants may retain the pipe; never wait indefinitely for them.
    reader.join(timeout=1)
    if reader.is_alive():
        truncated = True
    return VerificationResult(
        argv,
        None if timed_out else proc.returncode,
        bytes(chunks),
        truncated,
        time.monotonic() - start,
        timed_out,
    )


def load_blackbox_cases(path: Path) -> tuple[tuple[tuple[str, ...], bytes], ...]:
    """Load operator-supplied deterministic cases from a small JSON file."""
    if path.is_symlink():
        raise ValueError("Cases file must not be a symlink")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 1024 * 1024:
        raise ValueError("Cases file must be a bounded regular file")
    try:
        document = json.loads(path.read_bytes())
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("Cases file is not valid JSON") from exc
    if not isinstance(document, list) or not 1 <= len(document) <= 100:
        raise ValueError("Cases file must contain one to one hundred cases")
    cases = []
    for item in document:
        if not isinstance(item, dict) or set(item) != {"args", "stdout"}:
            raise ValueError("Each case must contain exactly args and stdout")
        args = item["args"]
        stdout = item["stdout"]
        if not isinstance(args, list) or not isinstance(stdout, str):
            raise ValueError("Case args must be a list and stdout a string")
        cases.append((tuple(args), stdout.encode("utf-8")))
    return tuple(cases)


def verify_blackbox(
    workspace: Path,
    program: str,
    cases: tuple[tuple[tuple[str, ...], bytes], ...],
    timeout: float = 10,
    *,
    state_dir: Path | None = None,
) -> VerificationResult:
    """Compare a Python CLI's output against trusted cases outside the child.

    The child cannot decide pass/fail: it supplies only output and an exit status.
    This supports deterministic CLI contracts, not arbitrary test frameworks or
    guarantees against solutions hard-coding the selected cases.
    """
    from delegraft.isolation import IsolationUnavailable
    from delegraft.platform.factory import get_sandbox_backend

    root = workspace.resolve(strict=True)
    relative = Path(program)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("Program must be a relative workspace path")
    target = (root / relative).resolve(strict=True)
    if root not in target.parents or not target.is_file():
        raise ValueError("Program escapes workspace or is not a file")
    if not cases or len(cases) > 100 or timeout <= 0 or timeout > 60:
        raise ValueError("Invalid verification limits")
    sandbox = get_sandbox_backend()
    if not sandbox.available():
        raise IsolationUnavailable("A protected sandbox backend is unavailable")
    start = time.monotonic()
    for args, expected in cases:
        if (
            not isinstance(args, tuple)
            or len(args) > 20
            or any(
                not isinstance(arg, str) or len(arg) > 1024 or "\0" in arg
                for arg in args
            )
            or not isinstance(expected, bytes)
            or len(expected) > 65536
        ):
            raise ValueError("Invalid test case")
        command = (
            "/usr/bin/python3",
            "-I",
            "-S",
            "/workspace/" + relative.as_posix(),
            *args,
        )
        result = sandbox.run(
            root, command, timeout, state_dir=state_dir, readonly_workspace=True
        )
        if (
            result.timed_out
            or result.truncated
            or result.exit_code != 0
            or result.output != expected
        ):
            return VerificationResult(
                (),
                1,
                b"Black-box verification failed",
                False,
                time.monotonic() - start,
                result.timed_out,
            )
    return VerificationResult(
        (), 0, b"Black-box verification passed", False, time.monotonic() - start, False
    )
