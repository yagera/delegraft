"""Initial CLI; commands are added only when implemented."""

import argparse
import json
import shutil
import subprocess

from delegraft.platform.factory import get_capabilities, get_executables


def inspect_client(name: str, executable: str) -> dict:
    resolved = get_executables().find(executable)
    result = {"executable": resolved, "available": bool(resolved), "capabilities": None}
    if name != "opencode" or not resolved:
        return result
    try:
        completed = subprocess.run(
            [resolved, "run", "--help"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return result
    if completed.returncode == 0:
        help_text = completed.stdout
        result["capabilities"] = {
            "json_output": "--format" in help_text and "json" in help_text,
            "session_selection": "--session" in help_text,
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(prog="delegraft")
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor", help="Inspect agent executables")
    doctor.add_argument("--json", action="store_true")
    doctor.add_argument(
        "--platform", action="store_true", help="Show operating system and architecture"
    )
    doctor.add_argument(
        "--capabilities",
        action="store_true",
        help="Show detected platform capabilities",
    )
    doctor.add_argument(
        "--state-dir",
        help="Inspect recorded experimental cgroup leases without terminating them",
    )
    doctor.add_argument(
        "--codex", default="codex", help="Codex executable name or absolute path"
    )
    doctor.add_argument(
        "--opencode",
        default="opencode",
        help="OpenCode executable name or absolute path",
    )
    mcp = sub.add_parser("mcp", help="MCP server")
    mcp_sub = mcp.add_subparsers(dest="mcp_command", required=True)
    serve_parser = mcp_sub.add_parser("serve", help="Serve MCP over stdio")
    serve_parser.add_argument(
        "--trusted-local",
        action="store_true",
        help="Explicitly enable trusted local execution; not a sandbox",
    )
    serve_parser.add_argument("--project", help="Single approved Git repository")
    serve_parser.add_argument(
        "--worktrees", help="Existing directory outside the project"
    )
    serve_parser.add_argument("--config", help="Optional [agent] TOML config file")
    serve_parser.add_argument(
        "--verifier", help="Trusted Python verifier outside the project"
    )
    serve_parser.add_argument(
        "--verification-mode",
        choices=("command", "blackbox"),
        default="command",
        help="command: trusted Python file; blackbox: isolated deterministic CLI cases",
    )
    serve_parser.add_argument(
        "--blackbox-program",
        help="Workspace-relative Python program for blackbox verification",
    )
    serve_parser.add_argument(
        "--blackbox-cases", help="Trusted JSON cases file outside the project"
    )
    serve_parser.add_argument(
        "--protected-egress",
        action="store_true",
        help="Use the protected bubblewrap/egress-broker path; requires --trusted-local",
    )
    serve_parser.add_argument(
        "--identity", help="Private separate OpenCode identity root"
    )
    serve_parser.add_argument(
        "--allow",
        action="append",
        default=[],
        help="Allowed provider destination HOST:PORT (repeatable)",
    )
    serve_parser.add_argument("--bwrap", default="bwrap", help="bubblewrap executable")
    serve_parser.add_argument("--opencode")
    serve_parser.add_argument("--model")
    serve_parser.add_argument("--timeout", type=int)
    for action in ("connect", "disconnect"):
        connection = sub.add_parser(
            action, help=f"{action.title()} a selected client configuration"
        )
        client_sub = connection.add_subparsers(dest="client", required=True)
        codex = client_sub.add_parser("codex")
        codex.add_argument(
            "--config", required=True, help="Explicit Codex TOML configuration path"
        )
        codex.add_argument(
            "--confirm",
            action="store_true",
            help="Apply the previewed change and create a private backup",
        )
        if action == "connect":
            codex.add_argument(
                "--state-dir",
                required=True,
                help="Absolute private state directory for this server",
            )
            codex.add_argument(
                "--executable",
                default=shutil.which("delegraft"),
                help="Absolute Delegraft executable",
            )
    agents = sub.add_parser("agents", help="Inspect available agent clients")
    agent_sub = agents.add_subparsers(dest="agents_command", required=True)
    agents_list = agent_sub.add_parser("list")
    agents_list.add_argument("--json", action="store_true")
    agents_list.add_argument("--opencode", default="opencode")
    metrics = sub.add_parser("metrics", help="Show observed task usage")
    metrics.add_argument("task_id")
    metrics.add_argument("--state-dir", required=True)
    task = sub.add_parser("task", help="Inspect or apply task changes")
    task_sub = task.add_subparsers(dest="task_command", required=True)
    list_parser = task_sub.add_parser("list")
    list_parser.add_argument("--state-dir", required=True)
    for name in ("status", "diff"):
        view = task_sub.add_parser(name)
        view.add_argument("task_id")
        view.add_argument("--state-dir", required=True)
    cancel_parser = task_sub.add_parser(
        "cancel", help="Request cancellation from the owning server"
    )
    cancel_parser.add_argument("task_id")
    cancel_parser.add_argument("--state-dir", required=True)
    apply_parser = task_sub.add_parser(
        "apply", help="Preview or apply an accepted patch"
    )
    apply_parser.add_argument("task_id")
    apply_parser.add_argument("--state-dir", required=True)
    apply_parser.add_argument("--project", required=True)
    apply_parser.add_argument(
        "--confirm", help="SHA-256 of the reviewed patch; omit to preview"
    )
    apply_parser.add_argument(
        "--reverse",
        action="store_true",
        help="Reverse the exact accepted patch; requires --confirm",
    )
    args = parser.parse_args()
    if args.command in ("connect", "disconnect"):
        import sys
        from pathlib import Path
        from delegraft.codex_connection import ConnectionError, connect, disconnect

        try:
            config = Path(args.config).expanduser().absolute()
            if args.command == "connect":
                if not args.executable:
                    raise ConnectionError("Delegraft executable not found")
                result = connect(
                    config,
                    Path(args.executable),
                    Path(args.state_dir).expanduser(),
                    confirm=args.confirm,
                )
            else:
                result = disconnect(config, confirm=args.confirm)
            print(json.dumps(result))
        except (ConnectionError, OSError, UnicodeError) as exc:
            print(f"delegraft: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        return
    if args.command == "agents":
        result = {"id": "opencode", **inspect_client("opencode", args.opencode)}
        print(
            json.dumps(result)
            if args.json
            else f"opencode: {result['executable'] or 'not found'}"
        )
        return
    if args.command == "metrics" or (
        args.command == "task" and args.task_command in ("list", "status", "diff")
    ):
        import sqlite3
        import sys
        from pathlib import Path
        from delegraft.state import StateSecurityError, prepare_state_directory
        from delegraft.usage import summary
        from delegraft.security import require_no_known_secrets
        from delegraft.workspace import Workspace, changes, WorkspaceError

        try:
            state_dir = prepare_state_directory(Path(args.state_dir), create=False)
            db = state_dir / "tasks.sqlite3"
            if not db.is_file():
                print("delegraft: state database does not exist", file=sys.stderr)
                raise SystemExit(1)
        except (StateSecurityError, OSError) as exc:
            print(f"delegraft: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        try:
            with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
                if args.command == "task" and args.task_command == "list":
                    rows = conn.execute(
                        "SELECT id,state FROM tasks ORDER BY rowid DESC LIMIT 100"
                    ).fetchall()
                    print(json.dumps([{"task_id": r[0], "state": r[1]} for r in rows]))
                else:
                    row = conn.execute(
                        "SELECT state FROM tasks WHERE id=?", (args.task_id,)
                    ).fetchone()
                    if row is None:
                        raise ValueError("Task not found")
                    if args.command == "metrics":
                        print(json.dumps(summary(conn, args.task_id)))
                    elif args.task_command == "status":
                        print(json.dumps({"task_id": args.task_id, "state": row[0]}))
                    else:
                        details = conn.execute(
                            "SELECT workspace,base FROM task_details WHERE task_id=?",
                            (args.task_id,),
                        ).fetchone()
                        if not details:
                            raise ValueError("Workspace not available")
                        patch, _ = changes(Workspace(Path(details[0]), details[1]))
                        require_no_known_secrets(patch)
                        sys.stdout.buffer.write(patch)
        except (
            ValueError,
            sqlite3.Error,
            WorkspaceError,
            OSError,
            subprocess.SubprocessError,
        ) as exc:
            print(f"delegraft: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        return
    if args.command == "task" and args.task_command == "cancel":
        import asyncio
        import sys
        from pathlib import Path
        from delegraft.control import ControlError, cancel_task
        from delegraft.state import StateSecurityError, prepare_state_directory

        try:
            state_dir = prepare_state_directory(Path(args.state_dir), create=False)
            result = asyncio.run(cancel_task(state_dir, args.task_id))
            print(json.dumps(result))
            if "error" in result:
                raise SystemExit(1)
        except (ControlError, OSError, StateSecurityError) as exc:
            print(f"delegraft: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        return
    if args.command == "task":
        import asyncio
        import sys
        from pathlib import Path
        from delegraft.adapters.opencode import OpenCodeAdapter
        from delegraft.apply import apply, preview, rollback
        from delegraft.manager import TaskManager
        from delegraft.ownership import OwnershipError
        from delegraft.state import StateSecurityError, prepare_state_directory
        from delegraft.workspace import WorkspaceError

        if args.reverse and not args.confirm:
            parser.error("--reverse requires --confirm")
        manager = None
        try:
            state_dir = prepare_state_directory(Path(args.state_dir), create=False)
            if not (state_dir / "tasks.sqlite3").is_file():
                raise ValueError("State database does not exist")
            manager = TaskManager(state_dir, OpenCodeAdapter())
            project = Path(args.project)
            if args.reverse:
                print(
                    "reversed:",
                    rollback(manager.store, args.task_id, project, args.confirm),
                )
            elif args.confirm:
                print(
                    "applied:",
                    apply(manager.store, args.task_id, project, args.confirm),
                )
            else:
                patch, digest = preview(manager.store, args.task_id, project)
                sys.stdout.buffer.write(patch)
                sys.stdout.buffer.flush()
                print(f"\nSHA-256: {digest}")
        except (
            ValueError,
            KeyError,
            OSError,
            OwnershipError,
            WorkspaceError,
            subprocess.SubprocessError,
        ) as exc:
            print(f"delegraft: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        finally:
            if manager is not None:
                asyncio.run(manager.close())
        return
    if args.command == "mcp":
        from delegraft.mcp_server import serve
        import sys
        from pathlib import Path

        settings = None
        if args.trusted_local and args.protected_egress:
            parser.error(
                "Choose either --trusted-local or --protected-egress, not both"
            )
        if args.trusted_local or args.protected_egress:
            from delegraft.config import AgentConfig, load_agent

            try:
                config = load_agent(Path(args.config)) if args.config else AgentConfig()
            except (OSError, ValueError) as exc:
                parser.error(f"Invalid agent configuration: {exc}")
            executable = args.opencode or config.executable
            model = args.model or config.model
            timeout = config.timeout_seconds if args.timeout is None else args.timeout
            if not all((args.project, args.worktrees)) or timeout < 1:
                parser.error(
                    "Trusted Local requires --project, --worktrees and positive --timeout"
                )
            repo, root = (
                Path(value).resolve(strict=True)
                for value in (args.project, args.worktrees)
            )
            if not repo.is_dir() or not root.is_dir():
                parser.error("Invalid project or worktree root")
            if repo == root or repo in root.parents:
                parser.error("Worktrees must be outside the project")
            if shutil.which(executable) is None:
                parser.error("OpenCode executable not found")
            settings = {
                "repo": repo,
                "root": root,
                "model": model,
                "executable": executable,
                "timeout": timeout,
                "verification_mode": args.verification_mode,
                "max_repair_rounds": config.max_repair_rounds,
            }
            if args.verification_mode == "command":
                if not args.verifier:
                    parser.error("Command verification requires --verifier")
                verifier = Path(args.verifier).resolve(strict=True)
                if (
                    not verifier.is_file()
                    or repo == verifier
                    or repo in verifier.parents
                ):
                    parser.error("Verifier must be a file outside the project")
                settings["verification"] = (sys.executable, "-I", str(verifier))
            else:
                if not args.blackbox_program or not args.blackbox_cases:
                    parser.error(
                        "Blackbox verification requires --blackbox-program and --blackbox-cases"
                    )
                cases_file = Path(args.blackbox_cases).resolve(strict=True)
                if not cases_file.is_file():
                    parser.error("Blackbox cases must be a regular file")
                if repo == cases_file or repo in cases_file.parents:
                    parser.error("Blackbox cases must be outside the project")
                if root == cases_file or root in cases_file.parents:
                    parser.error("Blackbox cases must be outside the worktree root")
                program = Path(args.blackbox_program)
                if program.is_absolute() or ".." in program.parts or not program.parts:
                    parser.error("Blackbox program must be a relative workspace path")
                from delegraft.verification import load_blackbox_cases

                try:
                    cases = load_blackbox_cases(cases_file)
                except (OSError, ValueError) as exc:
                    parser.error(f"Invalid blackbox cases: {exc}")
                settings["blackbox_program"] = args.blackbox_program
                settings["blackbox_cases"] = cases
            if args.protected_egress:
                if args.verification_mode != "blackbox":
                    parser.error("Protected egress requires blackbox verification")
                if not args.identity or not args.allow:
                    parser.error(
                        "Protected egress requires --identity and at least one --allow HOST:PORT"
                    )
                from delegraft.adapters.protected_opencode import (
                    ProtectedOpenCodeConfig,
                )
                from delegraft.egress import Destination, EgressPolicy
                from delegraft.platform.factory import get_paths

                identity = Path(args.identity).resolve(strict=True)
                if not identity.is_dir():
                    parser.error("Identity root must be a directory")
                destinations = []
                for value in args.allow:
                    if value.count(":") != 1:
                        parser.error(f"Invalid destination (use HOST:PORT): {value}")
                    host, port_text = value.rsplit(":", 1)
                    if not port_text.isdigit():
                        parser.error(f"Invalid destination port: {value}")
                    try:
                        destinations.append(Destination(host, int(port_text)))
                    except ValueError as exc:
                        parser.error(str(exc))
                settings["protected"] = ProtectedOpenCodeConfig(
                    executable=executable,
                    state_dir=get_paths().state,
                    policy=EgressPolicy(destinations),
                    identity_root=identity,
                    timeout_seconds=float(timeout),
                    bwrap=args.bwrap,
                )
                settings["protected_egress"] = True
            if not args.protected_egress:
                print(
                    "WARNING: Trusted Local runs the agent with your user permissions; it is not an OS sandbox.",
                    file=sys.stderr,
                )
        elif any(
            (
                args.project,
                args.worktrees,
                args.verifier,
                args.blackbox_program,
                args.blackbox_cases,
                args.identity,
                args.allow,
                args.protected_egress,
            )
        ):
            parser.error(
                "Project, worktrees and verification options require --trusted-local"
            )
        serve(settings)
        return
    if args.command == "doctor":
        result = {
            name: inspect_client(name, executable)
            for name, executable in (
                ("codex", args.codex),
                ("opencode", args.opencode),
                ("git", "git"),
            )
        }
        capabilities = get_capabilities()
        if args.platform:
            result["platform"] = {
                "system": capabilities.system,
                "release": capabilities.release,
                "machine": capabilities.machine,
                "architecture": capabilities.architecture,
                "python": capabilities.python,
            }
        if args.capabilities:
            result["capabilities"] = capabilities.as_dict()
        if args.state_dir:
            from pathlib import Path
            from delegraft.cgroups import CgroupUnavailable, inspect_leases

            try:
                result["cgroup_leases"] = inspect_leases(Path(args.state_dir))
            except (CgroupUnavailable, OSError) as exc:
                parser.error(f"Cannot inspect cgroup leases: {exc}")
        if args.json:
            print(json.dumps(result))
        else:
            for name, info in result.items():
                if name in {"cgroup_leases", "platform", "capabilities"}:
                    print(f"{name}: {json.dumps(info)}")
                    continue
                print(f"{name}: {info['executable'] or 'not found'}")
                if info["capabilities"] is not None:
                    print(f"  capabilities: {info['capabilities']}")
