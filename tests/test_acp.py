import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from delegraft.adapters.acp import AcpError, AcpTransport


@unittest.skipUnless(os.name == "posix", "fake ACP peer uses a POSIX shebang")
class AcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_permission_requires_explicit_response(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "fake-acp"
            executable.write_text("""#!/usr/bin/python3
import json,sys
for line in sys.stdin:
 m=json.loads(line)
 if m.get('method')=='initialize':
  print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':{'protocolVersion':1}}),flush=True)
  print(json.dumps({'jsonrpc':'2.0','method':'session/update','params':{'sessionId':'fixture','update':{'sessionUpdate':'agent_message_chunk'}}}),flush=True)
  print(json.dumps({'jsonrpc':'2.0','id':42,'method':'session/request_permission','params':{'options':[{'optionId':'once'},{'optionId':'reject'}]}}),flush=True)
 elif m.get('id')==42:
  open('permission-result.txt','w').write(m['result']['outcome']['optionId'])
""")
            executable.chmod(0o755)
            client = await AcpTransport.start(str(executable), Path(directory))
            try:
                result = await client.request("initialize", {"protocolVersion": 1})
                self.assertEqual(result["protocolVersion"], 1)
                update = await asyncio.wait_for(client.updates.get(), 2)
                self.assertEqual(update["sessionId"], "fixture")
                pending = await asyncio.wait_for(client.permissions.get(), 2)
                self.assertEqual(pending["request_id"], 42)
                with self.assertRaises(AcpError):
                    await client.respond_permission(42, "unknown")
                self.assertIn(42, client.permission_options)
                marker = Path(directory) / "permission-result.txt"
                self.assertFalse(marker.exists())
                await client.respond_permission(42, "reject")
                self.assertNotIn(42, client.permission_options)
                for _ in range(100):
                    if marker.exists():
                        break
                    await asyncio.sleep(0.01)
                self.assertEqual(marker.read_text(), "reject")
            finally:
                await client.close()
