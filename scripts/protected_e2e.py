#!/usr/bin/env python3
"""One protected live E2E. Requires explicit --confirm-live consent.

This script uses the MCP SDK client, the protected OpenCode adapter, bubblewrap,
cgroups, the Unix-socket egress broker, a separate identity and black-box
verification. It makes a real provider request only when explicitly confirmed.
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def make_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("print(0)\n")
    (repo / "opencode.json").write_text(
        json.dumps(
            {
                "model": "opencode/deepseek-v4.1-flash-free",
                "$schema": "https://opencode.ai/config.json",
            }
        )
    )
    git(repo, "init", "-q")
    git(repo, "add", "main.py", "opencode.json")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "initial",
    )
    return repo


async def call(session, name, arguments):
    result = await session.call_tool(name, arguments)
    if result.isError:
        raise RuntimeError(f"{name} failed: {result.model_dump()}")
    return result.structuredContent or json.loads(result.content[0].text)


async def wait_for(session, task_id: str, states: set[str], timeout: float) -> str:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        state = (await call(session, "get_task_status", {"task_id": task_id}))["state"]
        if state in states:
            return state
        await asyncio.sleep(0.1)
    raise TimeoutError(f"task did not reach {states}")


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", "from delegraft.cli import main; main()", *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


async def run(
    repo: Path,
    worktrees: Path,
    state: Path,
    cases: Path,
    identity: Path,
    model: str,
    allowed: list[str],
    timeout: int,
) -> dict:
    server_args = [
        sys.executable,
        "-c",
        "from delegraft.cli import main; main()",
        "mcp",
        "serve",
        "--protected-egress",
        "--project",
        str(repo),
        "--worktrees",
        str(worktrees),
        "--identity",
        str(identity),
        "--model",
        model,
        "--timeout",
        str(timeout),
        "--verification-mode",
        "blackbox",
        "--blackbox-program",
        "main.py",
        "--blackbox-cases",
        str(cases),
    ]
    for destination in allowed:
        server_args += ["--allow", destination]
    params = StdioServerParameters(
        command=sys.executable,
        args=server_args[1:],
        env=dict(os.environ, DELEGRAFT_STATE_DIR=str(state)),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            task_id = (
                await call(
                    session,
                    "delegate_task",
                    {
                        "prompt": "Change main.py so it prints exactly 42. Do not change any other file.",
                    },
                )
            )["task_id"]
            state_name = await wait_for(
                session,
                task_id,
                {"verification_pending", "failed", "timed_out"},
                timeout,
            )
            if state_name != "verification_pending":
                return {
                    "task_id": task_id,
                    "state": state_name,
                    "error": "worker did not reach verification",
                }
            diff = await call(session, "get_task_diff", {"task_id": task_id})
            verified = await call(session, "verify_task", {"task_id": task_id})
            if (
                verified["verification_exit"] != 0
                or verified["verification_timed_out"] is not False
            ):
                return {
                    "task_id": task_id,
                    "state": verified["state"],
                    "verification_exit": verified["verification_exit"],
                    "diff": diff.get("diff", "")[:4096],
                    "error": "verification failed",
                }
            accepted = await call(
                session, "review_task", {"task_id": task_id, "decision": "accept"}
            )
            return {
                "task_id": task_id,
                "state": accepted["state"],
                "diff": diff.get("diff", "")[:4096],
                "session_id": accepted.get("session_id"),
                "attempt_count": accepted.get("attempt_count"),
                "duration_seconds": accepted.get("duration_seconds"),
                "verification_exit": verified["verification_exit"],
                "provider_usage_last_step": accepted.get("provider_usage_last_step"),
                "provider_usage_aggregate": accepted.get("provider_usage_aggregate"),
                "provider_usage_unknown": accepted.get("provider_usage_unknown"),
            }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--confirm-live", action="store_true")
    parser.add_argument("--model", default="opencode/deepseek-v4.1-flash-free")
    parser.add_argument(
        "--identity", default=str(Path.home() / ".local/share/delegraft-identity")
    )
    parser.add_argument("--allow", action="append", default=["opencode.ai:443"])
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    if not args.live or not args.confirm_live:
        parser.error("Live generation requires both --live and --confirm-live")
    identity = Path(args.identity).expanduser().resolve(strict=True)
    if not identity.is_dir():
        parser.error("Identity root is not a directory")
    with tempfile.TemporaryDirectory(prefix="delegraft-protected-e2e-") as directory:
        root = Path(directory)
        repo = make_repo(root)
        worktrees = root / "worktrees"
        worktrees.mkdir(mode=0o700)
        state = root / "state"
        state.mkdir(mode=0o700)
        cases = root / "cases.json"
        cases.write_text(json.dumps([{"args": [], "stdout": "42\n"}]))
        result = asyncio.run(
            run(
                repo,
                worktrees,
                state,
                cases,
                identity,
                args.model,
                args.allow,
                args.timeout,
            )
        )
        if result.get("error"):
            print(json.dumps(result, indent=2))
            raise SystemExit(2)
        source_before_apply = (repo / "main.py").read_text()
        preview = run_cli(
            "task",
            "apply",
            result["task_id"],
            "--state-dir",
            str(state),
            "--project",
            str(repo),
        )
        digest = re.search(r"SHA-256: ([0-9a-f]{64})", preview.stdout).group(1)
        applied = run_cli(
            "task",
            "apply",
            result["task_id"],
            "--state-dir",
            str(state),
            "--project",
            str(repo),
            "--confirm",
            digest,
        )
        after_apply = (repo / "main.py").read_text()
        rolled = run_cli(
            "task",
            "apply",
            result["task_id"],
            "--state-dir",
            str(state),
            "--project",
            str(repo),
            "--reverse",
            "--confirm",
            digest,
        )
        after_rollback = (repo / "main.py").read_text()
        print(
            json.dumps(
                {
                    "mode": "protected-live",
                    "task": result,
                    "apply_digest": digest,
                    "source_before_apply": source_before_apply.strip(),
                    "applied_main": after_apply.strip(),
                    "rollback_main": after_rollback.strip(),
                    "apply_output": applied.stdout.strip(),
                    "rollback_output": rolled.stdout.strip(),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
