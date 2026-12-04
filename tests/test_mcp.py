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

    async def test_complete_fake_adapter_lifecycle_over_stdio(self):
        import asyncio
        import subprocess
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            (repo / 'answer.py').write_text('def answer():\n    return 0\n')
            git('add', 'answer.py')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            env = dict(os.environ, DELEGRAFT_STATE_DIR=str(root / 'state'), TEST_REPO=str(repo), TEST_WORKTREES=directory)
            script = Path(__file__).with_name('mcp_fixture_server.py')
            params = StdioServerParameters(command=sys.executable, args=[str(script)], env=env)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    async def call(name, args):
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.isError, result)
                        return result.structuredContent or json.loads(result.content[0].text)
                    submitted = await call('delegate_task', {'prompt': 'Fix the function'})
                    task_id = submitted['task_id']
                    for _ in range(100):
                        status = await call('get_task_status', {'task_id': task_id})
                        if status['state'] != 'running' and status['state'] != 'queued':
                            break
                        await asyncio.sleep(.02)
                    self.assertEqual(status['state'], 'verification_pending')
                    diff = await call('get_task_diff', {'task_id': task_id})
                    self.assertIn('+    return 42', diff['diff'])
                    checked = await call('verify_task', {'task_id': task_id})
                    self.assertEqual(checked['verification_exit'], 0)
                    review = await call('review_task', {'task_id': task_id, 'decision': 'accept'})
                    self.assertEqual(review['state'], 'accepted')
                    self.assertEqual(review['session_id'], 'fixture-session')
                    cleanup = await call('cleanup_task', {'task_id': task_id})
                    self.assertEqual(cleanup['error'], 'cleanup_refused')
            self.assertIn('return 0', (repo / 'answer.py').read_text())

    async def test_cli_cancel_reaches_mcp_owner(self):
        import asyncio
        import subprocess
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            (repo / 'answer.py').write_text('def answer():\n    return 0\n')
            git('add', 'answer.py')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            state = root / 'state'
            env = dict(os.environ, DELEGRAFT_STATE_DIR=str(state), TEST_REPO=str(repo), TEST_WORKTREES=directory, TEST_SLOW='1')
            params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name('mcp_fixture_server.py'))], env=env)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    submitted = await session.call_tool('delegate_task', {'prompt': 'test'})
                    task_id = (submitted.structuredContent or json.loads(submitted.content[0].text))['task_id']
                    process = await asyncio.create_subprocess_exec(sys.executable, '-c', 'from delegraft.cli import main; main()',
                        'task', 'cancel', task_id, '--state-dir', str(state), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                    stdout, stderr = await asyncio.wait_for(process.communicate(), 10)
                    self.assertEqual(process.returncode, 0, stderr)
                    self.assertEqual(json.loads(stdout)['state'], 'cancelled')
                    status = await session.call_tool('get_task_status', {'task_id': task_id})
                    self.assertIn('cancelled', json.dumps(status.model_dump()))
