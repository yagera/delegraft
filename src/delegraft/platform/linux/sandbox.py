"""Linux bubblewrap sandbox backend."""

import shutil
import sys
from pathlib import Path

from delegraft.platform.contracts import SandboxResult


class LinuxBubblewrapSandbox:
    name = "linux-bubblewrap"

    def available(self) -> bool:
        return sys.platform.startswith("linux") and shutil.which("bwrap") is not None

    def run(
        self,
        workspace: Path,
        argv: tuple[str, ...],
        timeout: float,
        *,
        state_dir: Path | None,
        readonly_workspace: bool,
    ) -> SandboxResult:
        from delegraft.isolation import _run_offline

        result = _run_offline(
            workspace,
            argv,
            timeout,
            state_dir=state_dir,
            readonly_workspace=readonly_workspace,
        )
        return SandboxResult(
            argv=result.argv,
            exit_code=result.exit_code,
            output=result.output,
            truncated=result.truncated,
            duration_seconds=result.duration_seconds,
            timed_out=result.timed_out,
        )
