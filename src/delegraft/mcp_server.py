"""Experimental read-only MCP interface; worker execution is fail-closed."""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from delegraft.adapters.opencode import OpenCodeAdapter, OpenCodeConfig
from delegraft.manager import TaskManager
from delegraft.profiles import ExecutionProfile, require_execution

manager: TaskManager | None = None
server_settings = None


@asynccontextmanager
async def lifespan(_server):
    global manager
    state_dir = Path(os.environ.get('DELEGRAFT_STATE_DIR', str(Path.home() / '.local/state/delegraft')))
    adapter = OpenCodeAdapter(OpenCodeConfig(executable=server_settings['executable'], timeout_seconds=server_settings['timeout'], standalone=True)) if server_settings else OpenCodeAdapter()
    manager = TaskManager(state_dir, adapter, execution_allowed=True) if server_settings else TaskManager(state_dir, adapter)
    if server_settings:
        manager.execution_settings = server_settings
    try:
        yield {}
    finally:
        await manager.close()
        manager = None


mcp = FastMCP('Delegraft', lifespan=lifespan)


@mcp.tool()
def list_agents() -> dict:
    """List configured experimental agents and execution availability."""
    enabled = bool(manager and manager.execution_allowed)
    return {'profile': 'trusted_local' if enabled else 'observe', 'agents': [{'id': 'opencode', 'transport': 'cli-jsonl', 'execution_enabled': enabled}]}


@mcp.tool()
async def delegate_task(prompt: str) -> dict:
    """Submit work to the explicitly configured project."""
    if manager is None or not manager.execution_allowed:
        return {'error': 'policy_denied', 'message': 'Execution is not enabled for this server'}
    settings = getattr(manager, 'execution_settings', None)
    if settings is None:
        return {'error': 'policy_denied', 'message': 'No approved project and execution settings'}
    try:
        task_id = manager.submit(settings['repo'], settings['root'], prompt, settings['model'])
        return {'task_id': task_id}
    except (ValueError, PermissionError) as exc:
        return {'error': 'policy_denied', 'message': str(exc)}


@mcp.tool()
async def get_task_status(task_id: str) -> dict:
    """Get a previously persisted task state."""
    if manager is None:
        return {'error': 'unavailable'}
    try:
        return {'task_id': task_id, 'state': manager.store.state(task_id).value}
    except KeyError:
        return {'error': 'not_found'}



@mcp.tool()
async def get_task_result(task_id: str) -> dict:
    """Return compact verification and review status."""
    if manager is None:
        return {'error': 'unavailable'}
    try:
        return manager.result(task_id)
    except KeyError:
        return {'error': 'not_found'}


@mcp.tool()
async def get_task_diff(task_id: str) -> dict:
    """Return a bounded task diff."""
    if manager is None:
        return {'error': 'unavailable'}
    try:
        diff, files = manager.diff(task_id)
        return {'diff': diff[:32768].decode('utf-8', 'replace'), 'truncated': len(diff) > 32768, 'files': files[:100]}
    except (KeyError, ValueError):
        return {'error': 'not_found'}


@mcp.tool()
async def review_task(task_id: str, decision: str) -> dict:
    """Record accept, reject, or request_changes after independent verification."""
    if manager is None:
        return {'error': 'unavailable'}
    try:
        manager.review(task_id, decision)
        return manager.result(task_id)
    except (KeyError, ValueError):
        return {'error': 'invalid_review_or_task'}



@mcp.tool()
async def cancel_task(task_id: str) -> dict:
    """Cancel a task owned by this server."""
    if manager is None:
        return {'error': 'unavailable'}
    try:
        await manager.cancel(task_id)
        return manager.result(task_id)
    except KeyError:
        return {'error': 'not_found_or_not_running'}


@mcp.tool()
async def verify_task(task_id: str) -> dict:
    """Run the verifier configured by the server operator, never by the worker."""
    if manager is None:
        return {'error': 'unavailable'}
    settings = getattr(manager, 'execution_settings', None)
    if settings is None or not settings.get('verification'):
        return {'error': 'policy_denied', 'message': 'No trusted verification command configured'}
    try:
        await manager.verify_task(task_id, settings['verification'])
        return manager.result(task_id)
    except (KeyError, ValueError):
        return {'error': 'invalid_state_or_task'}

def serve(settings=None):
    global server_settings
    server_settings = settings
    mcp.run(transport='stdio')
