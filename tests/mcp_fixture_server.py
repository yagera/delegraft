"""Deterministic MCP integration fixture; not a production execution backend."""
import os
import sys
from pathlib import Path
from delegraft.core import AgentEvent
import delegraft.mcp_server as server


class FakeAdapter:
    async def run(self, request):
        (request.workspace / 'answer.py').write_text('def answer():\n    return 42\n')
        yield AgentEvent('step_finish', {'type': 'step_finish', 'sessionID': 'fixture-session'})


OriginalManager = server.TaskManager


class TestManager(OriginalManager):
    def __init__(self, state_dir, _adapter):
        super().__init__(state_dir, FakeAdapter(), execution_allowed=True)
        self.execution_settings = {'repo': Path(os.environ['TEST_REPO']),
            'root': Path(os.environ['TEST_WORKTREES']), 'model': 'fixture',
            'verification': (sys.executable, '-B', '-c', 'import answer; assert answer.answer() == 42')}


server.TaskManager = TestManager
server.serve()
