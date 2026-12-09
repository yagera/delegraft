"""Experimental read-only MCP interface; worker execution is fail-closed."""

from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
from delegraft.adapters.opencode import OpenCodeAdapter, OpenCodeConfig
from delegraft.adapters.protected_opencode import ProtectedOpenCodeAdapter
from delegraft.manager import TaskManager
from delegraft.control import start_control, close_control
from delegraft.isolation import IsolationUnavailable
from delegraft.platform.factory import (
    get_containment_backend,
    get_local_ipc,
    get_paths,
    get_sandbox_backend,
)
from delegraft.profiles import ExecutionProfile
from delegraft.workspace import WorkspaceError

manager: TaskManager | None = None
server_settings = None


@asynccontextmanager
async def lifespan(_server):
    global manager
    state_dir = get_paths().state
    if server_settings and not get_containment_backend().available():
        raise RuntimeError(
            "Trusted Local requires an available process-containment backend"
        )
    protected = server_settings.get("protected") if server_settings else None
    if protected is not None:
        if not get_sandbox_backend().available():
            raise RuntimeError(
                "Protected execution requires an available sandbox backend"
            )
        adapter = ProtectedOpenCodeAdapter(protected)
    elif server_settings:
        # Direct adapter construction is an accepted MVP limitation; a full
        # adapter registry is deferred until after Preview.
        adapter = OpenCodeAdapter(
            OpenCodeConfig(
                executable=server_settings["executable"],
                timeout_seconds=server_settings["timeout"],
                standalone=True,
                state_dir=state_dir,
                contain=True,
            )
        )
    else:
        adapter = OpenCodeAdapter()
    if server_settings:
        manager = TaskManager(
            state_dir,
            adapter,
            profile=ExecutionProfile.SANDBOXED
            if protected is not None
            else ExecutionProfile.TRUSTED_LOCAL,
            project_allowed=True,
            backend_verified=protected is not None,
            trusted_local_consent=protected is None,
            max_repair_rounds=server_settings.get("max_repair_rounds", 3),
        )
        manager.execution_settings = server_settings
    else:
        manager = TaskManager(state_dir, adapter)
    control = None
    try:
        if get_local_ipc().available():
            control = await start_control(state_dir, manager)
        yield {}
    finally:
        if control is not None:
            await close_control(*control)
        await manager.close()
        manager = None


mcp = FastMCP("Delegraft", lifespan=lifespan)


@mcp.tool()
def list_agents() -> dict:
    """List configured experimental agents and execution availability."""
    enabled = bool(manager and manager.execution_allowed)
    return {
        "profile": manager.profile.value if manager else "observe",
        "agents": [
            {"id": "opencode", "transport": "cli-jsonl", "execution_enabled": enabled}
        ],
    }


@mcp.tool()
async def delegate_task(prompt: str) -> dict:
    """Submit work to the explicitly configured project."""
    if manager is None or not manager.execution_allowed:
        return {
            "error": "policy_denied",
            "message": "Execution is not enabled for this server",
        }
    settings = getattr(manager, "execution_settings", None)
    if settings is None:
        return {
            "error": "policy_denied",
            "message": "No approved project and execution settings",
        }
    try:
        task_id = manager.submit(
            settings["repo"], settings["root"], prompt, settings["model"]
        )
        return {"task_id": task_id}
    except (ValueError, PermissionError) as exc:
        return {"error": "policy_denied", "message": str(exc)}


@mcp.tool()
async def get_task_status(task_id: str) -> dict:
    """Get a previously persisted task state."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        return {"task_id": task_id, "state": manager.store.state(task_id).value}
    except KeyError:
        return {"error": "not_found"}


@mcp.tool()
async def get_task_result(task_id: str) -> dict:
    """Return compact verification and review status."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        return manager.result(task_id)
    except KeyError:
        return {"error": "not_found"}


@mcp.tool()
async def get_task_diff(task_id: str) -> dict:
    """Return a bounded task diff."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        diff, files = manager.diff(task_id)
        return {
            "diff": diff[:32768].decode("utf-8", "replace"),
            "truncated": len(diff) > 32768,
            "files": files[:100],
        }
    except (KeyError, ValueError, WorkspaceError):
        return {"error": "diff_unavailable_or_sensitive"}


@mcp.tool()
async def review_task(task_id: str, decision: str) -> dict:
    """Record accept, reject, or request_changes after independent verification."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        manager.review(task_id, decision)
        return manager.result(task_id)
    except (KeyError, ValueError):
        return {"error": "invalid_review_or_task"}


@mcp.tool()
async def cancel_task(task_id: str) -> dict:
    """Cancel a task owned by this server."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        await manager.cancel(task_id)
        return manager.result(task_id)
    except KeyError:
        return {"error": "not_found_or_not_running"}


@mcp.tool()
async def verify_task(task_id: str) -> dict:
    """Run the verifier configured by the server operator, never by the worker."""
    if manager is None:
        return {"error": "unavailable"}
    settings = getattr(manager, "execution_settings", None)
    if settings is None:
        return {
            "error": "policy_denied",
            "message": "No trusted verification configured",
        }
    try:
        if settings.get("verification_mode") == "blackbox":
            await manager.verify_task(
                task_id,
                (),
                blackbox=(settings["blackbox_program"], settings["blackbox_cases"]),
            )
        elif settings.get("verification"):
            await manager.verify_task(task_id, settings["verification"])
        else:
            return {
                "error": "policy_denied",
                "message": "No trusted verification configured",
            }
        return manager.result(task_id)
    except IsolationUnavailable:
        return {"error": "verification_unavailable"}
    except (KeyError, ValueError):
        return {"error": "invalid_state_or_task"}


@mcp.tool()
async def continue_task(task_id: str, feedback: str) -> dict:
    """Resume a worker session after changes were requested; at most three rounds."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        manager.continue_task(task_id, feedback)
        return {"task_id": task_id, "state": "queued"}
    except (ValueError, PermissionError) as exc:
        return {"error": "cannot_continue", "message": str(exc)}


@mcp.tool()
async def cleanup_task(task_id: str) -> dict:
    """Remove a terminal task's registered worktree only if completely clean."""
    if manager is None or not getattr(manager, "execution_settings", None):
        return {"error": "unavailable"}
    try:
        settings = manager.execution_settings
        manager.cleanup(task_id, settings["repo"], settings["root"])
        return {"task_id": task_id, "cleaned": True}
    except (ValueError, KeyError, WorkspaceError):
        return {"error": "cleanup_refused"}


@mcp.tool()
async def retry_rate_limited_task(task_id: str, instruction: str) -> dict:
    """Explicitly resume a rate-limited worker once with the same configured model."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        manager.retry_rate_limit(task_id, instruction)
        return {"task_id": task_id, "state": "queued"}
    except ValueError as exc:
        return {"error": "cannot_retry", "message": str(exc)}


@mcp.tool()
async def get_pending_approval(task_id: str) -> dict:
    """View an in-memory approval request; requests are not auto-approved."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        return manager.approval(task_id)
    except (ValueError, KeyError):
        return {"error": "no_pending_approval"}


@mcp.tool()
async def respond_approval(task_id: str, request_id: str | int, option_id: str) -> dict:
    """Respond explicitly with a displayed allow-once or reject-once option."""
    if manager is None:
        return {"error": "unavailable"}
    try:
        await manager.resolve_approval(task_id, request_id, option_id)
        return {"task_id": task_id, "state": "running"}
    except (ValueError, KeyError):
        return {"error": "approval_refused"}


def serve(settings=None):
    global server_settings
    server_settings = settings
    mcp.run(transport="stdio")
