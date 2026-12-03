import json
import os
import sys
import tempfile
import unittest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class McpTests(unittest.IsolatedAsyncioTestCase):
    async def test_handshake_and_fail_closed_call(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, DELEGRAFT_STATE_DIR=directory)
            params = StdioServerParameters(command=sys.executable, args=['-c',
                'from delegraft.mcp_server import serve; serve()'], env=env)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {tool.name for tool in tools.tools}
                    self.assertTrue({'list_agents', 'delegate_task', 'get_task_status', 'get_task_result', 'get_task_diff', 'review_task'} <= names)
                    status = await session.call_tool('get_task_status', {'task_id': 'unknown'})
                    self.assertIn('not_found', json.dumps(status.model_dump()))
                    result = await session.call_tool('delegate_task', {'prompt': 'test'})
                    self.assertIn('policy_denied', json.dumps(result.model_dump()))
