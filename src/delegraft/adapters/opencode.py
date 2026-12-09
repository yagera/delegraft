"""OpenCode JSONL transport. This is not a security sandbox."""
import asyncio
import json
import os
import shutil
import signal
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

from delegraft.cgroups import CgroupLease, CgroupUnavailable
from delegraft.core import AgentEvent, Capabilities, ExecutionRequest, ProviderRateLimited


class AdapterError(Exception):
    """The subprocess or its output could not be processed safely."""


class RateLimitError(AdapterError, ProviderRateLimited):
    """The provider explicitly reported a rate or free-tier limit."""


def parse_event(line: bytes, max_bytes: int = 1024 * 1024) -> AgentEvent:
    if len(line) > max_bytes:
        raise AdapterError("Event exceeds size limit")
    try:
        data = json.loads(line)
    except (ValueError, UnicodeDecodeError) as exc:
        raise AdapterError("Malformed JSON event") from exc
    if not isinstance(data, dict):
        raise AdapterError("Event must be an object")
    kind = data.get("type")
    if not isinstance(kind, str):
        raise AdapterError("Event type must be a string")
    return AgentEvent(kind=kind, raw=data)


@dataclass(frozen=True)
class OpenCodeConfig:
    executable: str = "opencode"
    standalone: bool = False
    timeout_seconds: float = 300
    max_event_bytes: int = 1024 * 1024
    max_output_bytes: int = 8 * 1024 * 1024
    state_dir: Path | None = None
    contain: bool = False

    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0 or self.max_event_bytes < 1 or self.max_output_bytes < 1:
            raise ValueError("Limits must be positive")
        if self.contain and self.state_dir is None:
            raise ValueError("Containment requires a state directory")


async def _terminate(process: asyncio.subprocess.Process) -> None:
    # The process group can survive its leader; signal it even if the leader exited.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        await asyncio.wait_for(process.wait(), 2)
    except TimeoutError:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    await process.wait()


class OpenCodeAdapter:
    def __init__(self, config: OpenCodeConfig = OpenCodeConfig()) -> None:
        self.config = config

    def capabilities(self) -> Capabilities:
        return Capabilities(streaming=True, continuation=True, cancellation=True)

    async def run(self, request: ExecutionRequest) -> AsyncIterator[AgentEvent]:
        workspace = Path(request.workspace)
        if not workspace.is_dir():
            raise AdapterError("Workspace is not a directory")
        if (not request.model or request.model.startswith("-") or not request.prompt
                or request.prompt.startswith("-")
                or (request.session_id is not None and (not request.session_id or request.session_id.startswith("-")))):
            raise AdapterError("Model and a non-option prompt are required")
        executable = self.config.executable
        lease = None
        if self.config.contain:
            resolved = shutil.which(executable)
            if resolved is None:
                raise AdapterError("Contained executable was not found")
            try:
                lease = CgroupLease.create(self.config.state_dir)
            except CgroupUnavailable as exc:
                raise AdapterError("Worker containment is unavailable") from exc
            launcher = Path(__file__).resolve().parents[1] / '_cgroup_exec.py'
            args = [sys.executable, '-I', '-S', str(launcher), str(lease.path), resolved]
        else:
            args = [executable]
        if self.config.standalone:
            args.append("--standalone")
        args += ["run", "--model", request.model, "--format", "json"]
        if request.session_id:
            args += ["--session", request.session_id]
        args.append(request.prompt)
        try:
            process = await asyncio.create_subprocess_exec(
                *args, cwd=workspace, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL, start_new_session=True,
                limit=self.config.max_event_bytes + 1,
            )
        except BaseException:
            if lease is not None:
                lease.close()
            raise
        assert process.stdout is not None
        total = 0
        try:
            async with asyncio.timeout(self.config.timeout_seconds):
                while True:
                    try:
                        line = await process.stdout.readline()
                    except ValueError as exc:
                        raise AdapterError("Event exceeds size limit") from exc
                    if not line:
                        break
                    total += len(line)
                    if total > self.config.max_output_bytes:
                        raise AdapterError("Output exceeds size limit")
                    event = parse_event(line, self.config.max_event_bytes)
                    yield event
                    if event.kind == 'error':
                        error = event.raw.get('error')
                        if isinstance(error, dict) and (error.get('status') == 429 or error.get('type') == 'provider.free-limit'):
                            raise RateLimitError('Provider rate limit reported')
                        raise AdapterError('OpenCode reported an error event')
                code = await process.wait()
                if code:
                    raise AdapterError(f"OpenCode exited with status {code}")
        finally:
            try:
                await _terminate(process)
            finally:
                if lease is not None:
                    lease.close()
