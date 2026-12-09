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
            params = StdioServerParameters(
                command=sys.executable,
                args=["-c", "from delegraft.mcp_server import serve; serve()"],
                env=env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {tool.name for tool in tools.tools}
                    self.assertTrue(
                        {
                            "list_agents",
                            "delegate_task",
                            "get_task_status",
                            "get_task_result",
                            "get_task_diff",
                            "review_task",
                        }
                        <= names
                    )
                    status = await session.call_tool(
                        "get_task_status", {"task_id": "unknown"}
                    )
                    self.assertIn("not_found", json.dumps(status.model_dump()))
                    result = await session.call_tool(
                        "delegate_task", {"prompt": "test"}
                    )
                    self.assertIn("policy_denied", json.dumps(result.model_dump()))

    async def test_complete_fake_adapter_lifecycle_over_stdio(self):
        import asyncio
        import subprocess
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

            git("init", "-q")
            (repo / "answer.py").write_text("def answer():\n    return 0\n")
            git("add", "answer.py")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            env = dict(
                os.environ,
                DELEGRAFT_STATE_DIR=str(root / "state"),
                TEST_REPO=str(repo),
                TEST_WORKTREES=directory,
                TEST_DEBUG="1",
            )
            script = Path(__file__).with_name("mcp_fixture_server.py")
            params = StdioServerParameters(
                command=sys.executable, args=[str(script)], env=env
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()

                    async def call(name, args):
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.isError, result)
                        return result.structuredContent or json.loads(
                            result.content[0].text
                        )

                    submitted = await call(
                        "delegate_task", {"prompt": "Fix the function"}
                    )
                    task_id = submitted["task_id"]
                    for _ in range(100):
                        status = await call("get_task_status", {"task_id": task_id})
                        if status["state"] != "running" and status["state"] != "queued":
                            break
                        await asyncio.sleep(0.02)
                    self.assertEqual(status["state"], "verification_pending")
                    diff = await call("get_task_diff", {"task_id": task_id})
                    self.assertIn("+    return 42", diff["diff"])
                    checked = await call("verify_task", {"task_id": task_id})
                    self.assertEqual(checked["verification_exit"], 0)
                    review = await call(
                        "review_task", {"task_id": task_id, "decision": "accept"}
                    )
                    self.assertEqual(review["state"], "accepted")
                    self.assertEqual(review["session_id"], "fixture-session")
                    cleanup = await asyncio.wait_for(
                        call("cleanup_task", {"task_id": task_id}), 15
                    )
                    self.assertEqual(cleanup["error"], "cleanup_refused")
            self.assertIn("return 0", (repo / "answer.py").read_text())

    @unittest.skipUnless(os.name == "posix", "Unix-socket cancellation is POSIX-only")
    async def test_cli_cancel_reaches_mcp_owner(self):
        import asyncio
        import subprocess
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

            git("init", "-q")
            (repo / "answer.py").write_text("def answer():\n    return 0\n")
            git("add", "answer.py")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            state = root / "state"
            env = dict(
                os.environ,
                DELEGRAFT_STATE_DIR=str(state),
                TEST_REPO=str(repo),
                TEST_WORKTREES=directory,
                TEST_SLOW="1",
            )
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(Path(__file__).with_name("mcp_fixture_server.py"))],
                env=env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    submitted = await session.call_tool(
                        "delegate_task", {"prompt": "test"}
                    )
                    task_id = (
                        submitted.structuredContent
                        or json.loads(submitted.content[0].text)
                    )["task_id"]
                    process = await asyncio.create_subprocess_exec(
                        sys.executable,
                        "-c",
                        "from delegraft.cli import main; main()",
                        "task",
                        "cancel",
                        task_id,
                        "--state-dir",
                        str(state),
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )
                    stdout, stderr = await asyncio.wait_for(process.communicate(), 10)
                    self.assertEqual(process.returncode, 0, stderr)
                    self.assertEqual(json.loads(stdout)["state"], "cancelled")
                    status = await session.call_tool(
                        "get_task_status", {"task_id": task_id}
                    )
                    self.assertIn("cancelled", json.dumps(status.model_dump()))

    @unittest.skipUnless(os.name == "posix", "fake ACP peer uses a POSIX shebang")
    async def test_acp_permission_requires_explicit_mcp_response(self):
        import asyncio
        import subprocess
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

            git("init", "-q")
            (repo / "answer.py").write_text("fixture")
            git("add", "answer.py")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            peer = root / "peer"
            peer.write_text("""#!/usr/bin/python3
import json,sys
prompt_id=None
for line in sys.stdin:
 m=json.loads(line); method=m.get('method'); i=m.get('id')
 if method=='initialize':
  print(json.dumps({'jsonrpc':'2.0','id':i,'result':{'protocolVersion':1}}),flush=True)
 elif method=='session/new':
  print(json.dumps({'jsonrpc':'2.0','id':i,'result':{'sessionId':'ses_fixture'}}),flush=True)
 elif method=='session/set_config_option':
  print(json.dumps({'jsonrpc':'2.0','id':i,'result':{}}),flush=True)
 elif method=='session/prompt':
  prompt_id=i
  print(json.dumps({'jsonrpc':'2.0','id':42,'method':'session/request_permission','params':{'toolCall':{'title':'Read fixture'},'options':[{'optionId':'reject','kind':'reject_once'}]}}),flush=True)
 elif i==42:
  print(json.dumps({'jsonrpc':'2.0','id':prompt_id,'result':{'stopReason':'end_turn'}}),flush=True)
""")
            peer.chmod(0o755)
            env = dict(
                os.environ,
                DELEGRAFT_STATE_DIR=str(root / "state"),
                TEST_REPO=str(repo),
                TEST_WORKTREES=directory,
                TEST_ACP_PEER=str(peer),
            )
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(Path(__file__).with_name("mcp_fixture_server.py"))],
                env=env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()

                    async def call(name, args):
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.isError, result)
                        return result.structuredContent or json.loads(
                            result.content[0].text
                        )

                    task_id = (await call("delegate_task", {"prompt": "fixture"}))[
                        "task_id"
                    ]
                    for _ in range(200):
                        state = (await call("get_task_status", {"task_id": task_id}))[
                            "state"
                        ]
                        if state == "waiting_for_approval":
                            break
                        await asyncio.sleep(0.01)
                    self.assertEqual(state, "waiting_for_approval")
                    request = await call("get_pending_approval", {"task_id": task_id})
                    self.assertEqual(request["request_id"], 42)
                    wrong = await call(
                        "respond_approval",
                        {"task_id": task_id, "request_id": 41, "option_id": "reject"},
                    )
                    self.assertEqual(wrong["error"], "approval_refused")
                    response = await call(
                        "respond_approval",
                        {"task_id": task_id, "request_id": 42, "option_id": "reject"},
                    )
                    self.assertEqual(response["state"], "running")
                    for _ in range(200):
                        state = (await call("get_task_status", {"task_id": task_id}))[
                            "state"
                        ]
                        if state == "verification_pending":
                            break
                        await asyncio.sleep(0.01)
                    self.assertEqual(state, "verification_pending")
