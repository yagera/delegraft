"""Experimental ACP stdio transport. Not yet connected to task execution or MCP."""
import asyncio
import json
from pathlib import Path


class AcpError(Exception):
    """ACP communication failed or the peer sent an unsupported message."""


class AcpTransport:
    def __init__(self, process):
        self.process = process
        self.next_id = 1
        self.pending = {}
        self.permissions = asyncio.Queue(maxsize=16)
        self.updates = asyncio.Queue(maxsize=128)
        self.permission_options = {}
        self.reader = asyncio.create_task(self._read())

    @classmethod
    async def start(cls, executable: str, workspace: Path, *, env=None):
        process = await asyncio.create_subprocess_exec(
            executable, 'acp', cwd=workspace, env=env, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True, limit=1024 * 1024)
        return cls(process)

    async def _send(self, message):
        if self.process.stdin is None:
            raise AcpError('ACP input unavailable')
        data = (json.dumps(message, separators=(',', ':')) + '\n').encode()
        if len(data) > 1024 * 1024:
            raise AcpError('ACP message too large')
        self.process.stdin.write(data)
        await self.process.stdin.drain()

    async def _read(self):
        try:
            while True:
                line = await self.process.stdout.readline()
                if not line:
                    break
                message = json.loads(line)
                if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
                    raise AcpError('Invalid ACP message')
                identifier = message.get('id')
                method = message.get('method')
                if method == 'session/request_permission' and identifier is not None:
                    params = message.get('params')
                    options = params.get('options') if isinstance(params, dict) else None
                    if not isinstance(options, list) or not options or self.permissions.full() or identifier in self.permission_options:
                        raise AcpError('Invalid or excessive permission requests')
                    valid = {o.get('optionId') for o in options if isinstance(o, dict) and isinstance(o.get('optionId'), str)}
                    if not valid:
                        raise AcpError('Permission request has no options')
                    self.permission_options[identifier] = valid
                    self.permissions.put_nowait({'request_id': identifier, 'params': params})
                elif method == 'session/update' and identifier is None:
                    params = message.get('params')
                    if not isinstance(params, dict) or self.updates.full():
                        raise AcpError('Invalid or excessive session updates')
                    self.updates.put_nowait(params)
                elif method and identifier is not None:
                    await self._send({'jsonrpc': '2.0', 'id': identifier, 'error': {'code': -32601, 'message': 'Unsupported request'}})
                elif identifier in self.pending:
                    future = self.pending.pop(identifier)
                    if 'error' in message:
                        future.set_exception(AcpError('ACP request failed'))
                    else:
                        future.set_result(message.get('result'))
        except (ValueError, TypeError, KeyError, OSError, asyncio.LimitOverrunError) as exc:
            error = AcpError('Invalid or oversized ACP stream')
        except AcpError as exc:
            error = exc
        else:
            error = AcpError('ACP stream closed')
        for future in self.pending.values():
            if not future.done():
                future.set_exception(error)
        self.pending.clear()

    async def request(self, method: str, params: dict, timeout: float = 15):
        identifier = self.next_id
        self.next_id += 1
        future = asyncio.get_running_loop().create_future()
        self.pending[identifier] = future
        try:
            await self._send({'jsonrpc': '2.0', 'id': identifier, 'method': method, 'params': params})
            return await asyncio.wait_for(future, timeout)
        finally:
            self.pending.pop(identifier, None)

    async def initialize(self):
        return await self.request('initialize', {'protocolVersion': 1, 'clientCapabilities': {},
                                                  'clientInfo': {'name': 'delegraft', 'version': '0.1'}})

    async def new_session(self, workspace: Path):
        if not workspace.is_absolute():
            raise AcpError('Session workspace must be absolute')
        return await self.request('session/new', {'cwd': str(workspace), 'mcpServers': []})

    async def load_session(self, workspace: Path, session_id: str):
        if not workspace.is_absolute() or not session_id:
            raise AcpError('Workspace and session ID are required')
        return await self.request('session/load', {'cwd': str(workspace), 'sessionId': session_id, 'mcpServers': []})

    async def cancel_session(self, session_id: str):
        if not session_id:
            raise AcpError('Session ID is required')
        await self._send({'jsonrpc': '2.0', 'method': 'session/cancel', 'params': {'sessionId': session_id}})

    async def respond_permission(self, request_id, option_id: str):
        options = self.permission_options.get(request_id)
        if options is None or option_id not in options:
            raise AcpError('Unknown permission request or option')
        await self._send({'jsonrpc': '2.0', 'id': request_id,
                          'result': {'outcome': {'outcome': 'selected', 'optionId': option_id}}})
        del self.permission_options[request_id]

    async def close(self):
        from delegraft.adapters.opencode import _terminate
        await _terminate(self.process)
        try:
            await asyncio.wait_for(self.reader, 2)
        except asyncio.TimeoutError:
            pass
        for future in self.pending.values():
            if not future.done():
                future.set_exception(AcpError('ACP transport closed'))
        self.pending.clear()
