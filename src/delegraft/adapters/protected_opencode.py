"""Experimental protected OpenCode adapter.

This adapter is the minimal checked path for an externally enforced egress
boundary: bubblewrap network namespace, a Unix-socket broker, a sandbox-side
loopback bridge, a separate identity directory and an owned cgroup lease. It is selected only by the explicit protected-egress MCP options; it is not the default.
"""

import asyncio
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

from delegraft.adapters.opencode import (
    AdapterError,
    RateLimitError,
    _terminate,
    parse_event,
)
from delegraft.core import Capabilities, ExecutionRequest
from delegraft.egress import EgressBroker, EgressPolicy
from delegraft.platform.contracts import PlatformSecurityError
from delegraft.platform.factory import get_containment_backend, get_process_controller
from delegraft.state import prepare_state_directory


@dataclass(frozen=True)
class ProtectedOpenCodeConfig:
    executable: str
    state_dir: Path
    policy: EgressPolicy
    identity_root: Path | None = None
    timeout_seconds: float = 300
    max_event_bytes: int = 1024 * 1024
    max_output_bytes: int = 8 * 1024 * 1024
    bwrap: str = "bwrap"

    def __post_init__(self):
        if self.timeout_seconds <= 0:
            raise ValueError("Timeout must be positive")
        if self.max_event_bytes < 1 or self.max_output_bytes < 1:
            raise ValueError("Limits must be positive")


class ProtectedOpenCodeAdapter:
    def __init__(self, config: ProtectedOpenCodeConfig):
        self.config = config

    def capabilities(self) -> Capabilities:
        return Capabilities(streaming=True, continuation=True, cancellation=True)

    def _identity_paths(self):
        if self.config.identity_root is None:
            return None, {
                "HOME": "/tmp/home",
                "XDG_CONFIG_HOME": "/tmp/oc/config",
                "XDG_DATA_HOME": "/tmp/oc/data",
                "XDG_STATE_HOME": "/tmp/oc/state",
                "XDG_CACHE_HOME": "/tmp/oc/cache",
            }
        root = prepare_state_directory(self.config.identity_root, create=False)
        for name in ("home", "config", "data", "state", "cache"):
            path = root / name
            path.mkdir(mode=0o700, parents=False, exist_ok=True)
            prepare_state_directory(path, create=False)
        return root, {
            "HOME": "/identity/home",
            "XDG_CONFIG_HOME": "/identity/config",
            "XDG_DATA_HOME": "/identity/data",
            "XDG_STATE_HOME": "/identity/state",
            "XDG_CACHE_HOME": "/identity/cache",
        }

    def _command(self, request: ExecutionRequest, workspace: Path) -> list[str]:
        executable = shutil.which(self.config.executable)
        bwrap = shutil.which(self.config.bwrap)
        if executable is None or bwrap is None:
            raise AdapterError("OpenCode or bubblewrap was not found")
        launcher = Path(__file__).resolve().parents[1] / "sandbox_launcher.py"
        bridge = Path(__file__).resolve().parents[1] / "egress_bridge.py"
        identity, environment = self._identity_paths()
        mounts = [
            bwrap,
            "--unshare-all",
            "--die-with-parent",
            "--new-session",
            "--ro-bind",
            "/usr",
            "/usr",
            "--ro-bind",
            "/lib",
            "/lib",
            "--ro-bind",
            "/lib64",
            "/lib64",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            "--tmpfs",
            "/home",
            "--dir",
            "/run",
            "--dir",
            "/etc",
            "--ro-bind",
            "/etc/ssl",
            "/etc/ssl",
            "--ro-bind",
            str(launcher),
            "/run/launcher.py",
            "--ro-bind",
            str(bridge),
            "/run/egress_bridge.py",
            "--ro-bind",
            str(self._broker_socket),
            "/run/egress.sock",
            "--ro-bind",
            executable,
            "/run/opencode",
            "--bind",
            str(workspace),
            "/workspace",
            "--chdir",
            "/workspace",
        ]
        if identity is not None:
            mounts += ["--bind", str(identity), "/identity"]
        mounts += ["--clearenv", "--setenv", "PATH", "/usr/bin:/bin"]
        for key, value in environment.items():
            mounts += ["--setenv", key, value]
        mounts += [
            "--setenv",
            "HTTP_PROXY",
            "http://127.0.0.1:18080",
            "--setenv",
            "HTTPS_PROXY",
            "http://127.0.0.1:18080",
            "--setenv",
            "NO_PROXY",
            "127.0.0.1,localhost",
            "--setenv",
            "SSL_CERT_FILE",
            "/etc/ssl/certs/ca-certificates.crt",
            "--",
            "/usr/bin/python3",
            "-I",
            "-S",
            "/run/launcher.py",
            "run",
            "--standalone",
            "--model",
            request.model,
            "--format",
            "json",
        ]
        if request.session_id:
            mounts += ["--session", request.session_id]
        mounts.append(request.prompt)
        return mounts

    async def run(self, request: ExecutionRequest):
        workspace = Path(request.workspace)
        if not workspace.is_dir():
            raise AdapterError("Workspace is not a directory")
        if not request.model or request.model.startswith("-") or not request.prompt:
            raise AdapterError("Model and a non-option prompt are required")
        self._broker_socket = self.config.state_dir / (
            "egress-" + uuid.uuid4().hex + ".sock"
        )
        broker = EgressBroker(self._broker_socket, self.config.policy)
        lease = None
        process = None
        try:
            broker.start()
            try:
                lease = get_containment_backend().create(self.config.state_dir)
            except PlatformSecurityError as exc:
                raise AdapterError("Protected containment is unavailable") from exc
            args = self._command(request, workspace)
            launcher = Path(__file__).resolve().parents[1] / "_cgroup_exec.py"
            wrapped = [
                sys.executable,
                "-I",
                "-S",
                str(launcher),
                str(lease.path),
                *args,
            ]
            process = await asyncio.create_subprocess_exec(
                *wrapped,
                cwd=workspace,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                limit=self.config.max_event_bytes + 1,
                **get_process_controller().popen_kwargs(),
            )
            assert process.stdout is not None
            total = 0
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
                    if event.kind == "error":
                        error = event.raw.get("error")
                        if isinstance(error, dict) and (
                            error.get("status") == 429
                            or error.get("type") == "provider.free-limit"
                        ):
                            raise RateLimitError("Provider rate limit reported")
                        raise AdapterError("OpenCode reported an error event")
                code = await process.wait()
                if code:
                    raise AdapterError(f"OpenCode exited with status {code}")
        finally:
            if process is not None:
                try:
                    await _terminate(process)
                except Exception:
                    pass
            if lease is not None:
                try:
                    lease.close()
                except Exception:
                    pass
            broker.close()
