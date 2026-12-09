import asyncio
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from delegraft.adapters.acp import AcpAdapter
from delegraft.core import State
from delegraft.manager import TaskManager


@unittest.skipUnless(os.name == "posix", "fake ACP peer uses a POSIX shebang")
class AcpManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_permission_waits_for_explicit_response(self):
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
            (repo / "file").write_text("fixture")
            git("add", "file")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            executable = root / "acp-peer"
            executable.write_text("""#!/usr/bin/python3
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
  print(json.dumps({'jsonrpc':'2.0','id':42,'method':'session/request_permission','params':{'toolCall':{'title':'Read fixture'},'options':[{'optionId':'once','kind':'allow_once'},{'optionId':'reject','kind':'reject_once'},{'optionId':'always','kind':'allow_always'}]}}),flush=True)
 elif i==42:
  open('permission-result','w').write(m['result']['outcome']['optionId'])
  print(json.dumps({'jsonrpc':'2.0','id':prompt_id,'result':{'stopReason':'end_turn'}}),flush=True)
""")
            executable.chmod(0o755)
            adapter = AcpAdapter(str(executable), timeout=10)
            manager = TaskManager(root / "state", adapter, execution_allowed=True)
            try:
                task_id = manager.submit(repo, root, "fixture", "model")
                for _ in range(200):
                    if manager.store.state(task_id) == State.WAITING_FOR_APPROVAL:
                        break
                    await asyncio.sleep(0.01)
                self.assertEqual(
                    manager.store.state(task_id), State.WAITING_FOR_APPROVAL
                )
                self.assertEqual(
                    manager.approval(task_id)["toolCall"]["title"], "Read fixture"
                )
                with self.assertRaises(ValueError):
                    await manager.resolve_approval(task_id, 41, "reject")
                with self.assertRaises(ValueError):
                    await manager.resolve_approval(task_id, 42, "always")
                self.assertEqual(
                    manager.store.state(task_id), State.WAITING_FOR_APPROVAL
                )
                await manager.resolve_approval(task_id, 42, "reject")
                await asyncio.wait_for(manager.running[task_id], 5)
                self.assertEqual(
                    manager.store.state(task_id), State.VERIFICATION_PENDING
                )
                workspace = Path(
                    manager.store.connection.execute(
                        "SELECT workspace FROM task_details WHERE task_id=?", (task_id,)
                    ).fetchone()[0]
                )
                self.assertEqual(
                    (workspace / "permission-result").read_text(), "reject"
                )
                self.assertNotIn("Read fixture", str(manager.store.events(task_id)))
            finally:
                await manager.close()
