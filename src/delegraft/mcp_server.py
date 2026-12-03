"""Experimental read-only MCP interface; worker execution is fail-closed."""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from delegraft.adapters.opencode import OpenCodeAdapter
from delegraft.manager import TaskManager

manager: TaskManager | None = None


@asynccontextmanager
async def lifespan(_server):
    global manager
    state_dir = Path(os.environ.get('DELEGRAFT_STATE_DIR', str(Path.home() / '.local/state/delegraft')))
    manager = TaskManager(state_dir, OpenCodeAdapter())
    try:
        yield {}
    finally:
        await manager.close()
        manager = None


mcp = FastMCP('Delegraft', lifespan=lifespan)


@mcp.tool()
def list_agents() -> dict:
    """List configured experimental agents and execution availability."""
    return {'agents': [{'id': 'opencode', 'transport': 'cli-jsonl', 'execution_enabled': False}]}


@mcp.tool()
def delegate_task(prompt: str) -> dict:
    """Submit a task; disabled until the worker has a verified isolation backend."""
    return {'error': 'policy_denied', 'message': 'Worker execution disabled: isolation is not verified'}


@mcp.tool()
def get_task_status(task_id: str) -> dict:
    """Get a previously persisted task state."""
    if manager is None:
        return {'error': 'unavailable'}
    try:
        return {'task_id': task_id, 'state': manager.store.state(task_id).value}
    except KeyError:
        return {'error': 'not_found'}


def serve():
    mcp.run(transport='stdio')
