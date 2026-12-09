"""Experimental ACP stdio transport. Not yet connected to task execution or MCP."""

import asyncio
import json
from pathlib import Path

from delegraft.platform.factory import get_process_controller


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
            executable,
            "acp",
            cwd=workspace,
            env=env,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=1024 * 1024,
            **get_process_controller().popen_kwargs(),
        )
        return cls(process)

    async def _send(self, message):
        if self.process.stdin is None:
            raise AcpError("ACP input unavailable")
        data = (json.dumps(message, separators=(",", ":")) + "\n").encode()
        if len(data) > 1024 * 1024:
            raise AcpError("ACP message too large")
        self.process.stdin.write(data)
        await self.process.stdin.drain()

    async def _read(self):
        try:
            while True:
                line = await self.process.stdout.readline()
                if not line:
                    break
                message = json.loads(line)
                if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                    raise AcpError("Invalid ACP message")
                identifier = message.get("id")
                method = message.get("method")
                if method == "session/request_permission" and identifier is not None:
                    params = message.get("params")
                    options = (
                        params.get("options") if isinstance(params, dict) else None
                    )
                    if (
                        not isinstance(options, list)
                        or not options
                        or self.permissions.full()
                        or identifier in self.permission_options
                    ):
                        raise AcpError("Invalid or excessive permission requests")
                    valid = {
                        o.get("optionId")
                        for o in options
                        if isinstance(o, dict) and isinstance(o.get("optionId"), str)
                    }
                    if not valid:
                        raise AcpError("Permission request has no options")
                    self.permission_options[identifier] = valid
                    self.permissions.put_nowait(
                        {"request_id": identifier, "params": params}
                    )
                elif method == "session/update" and identifier is None:
                    params = message.get("params")
                    if not isinstance(params, dict) or self.updates.full():
                        raise AcpError("Invalid or excessive session updates")
                    self.updates.put_nowait(params)
                elif method and identifier is not None:
                    await self._send(
                        {
                            "jsonrpc": "2.0",
                            "id": identifier,
                            "error": {"code": -32601, "message": "Unsupported request"},
                        }
                    )
                elif identifier in self.pending:
                    future = self.pending.pop(identifier)
                    if "error" in message:
                        future.set_exception(AcpError("ACP request failed"))
                    else:
                        future.set_result(message.get("result"))
        except (ValueError, TypeError, KeyError, OSError, asyncio.LimitOverrunError):
            error = AcpError("Invalid or oversized ACP stream")
        except AcpError as exc:
            error = exc
        else:
            error = AcpError("ACP stream closed")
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
            await self._send(
                {"jsonrpc": "2.0", "id": identifier, "method": method, "params": params}
            )
            return await asyncio.wait_for(future, timeout)
        finally:
            self.pending.pop(identifier, None)

    async def initialize(self):
        return await self.request(
            "initialize",
            {
                "protocolVersion": 1,
                "clientCapabilities": {},
                "clientInfo": {"name": "delegraft", "version": "0.1"},
            },
        )

    async def new_session(self, workspace: Path):
        if not workspace.is_absolute():
            raise AcpError("Session workspace must be absolute")
        return await self.request(
            "session/new", {"cwd": str(workspace), "mcpServers": []}
        )

    async def load_session(self, workspace: Path, session_id: str):
        if not workspace.is_absolute() or not session_id:
            raise AcpError("Workspace and session ID are required")
        return await self.request(
            "session/load",
            {"cwd": str(workspace), "sessionId": session_id, "mcpServers": []},
        )

    async def cancel_session(self, session_id: str):
        if not session_id:
            raise AcpError("Session ID is required")
        await self._send(
            {
                "jsonrpc": "2.0",
                "method": "session/cancel",
                "params": {"sessionId": session_id},
            }
        )

    async def respond_permission(self, request_id, option_id: str):
        options = self.permission_options.get(request_id)
        if options is None or option_id not in options:
            raise AcpError("Unknown permission request or option")
        await self._send(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"outcome": {"outcome": "selected", "optionId": option_id}},
            }
        )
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
                future.set_exception(AcpError("ACP transport closed"))
        self.pending.clear()


class AcpAdapter:
    """Experimental ACP adapter. Not enabled by the production MCP launcher."""

    def __init__(
        self, executable: str = "opencode", timeout: float = 300, *, environment=None
    ):
        if timeout <= 0:
            raise ValueError("Timeout must be positive")
        self.executable = executable
        self.timeout = timeout
        self.environment = environment
        self.clients = {}

    def capabilities(self):
        from delegraft.core import Capabilities

        return Capabilities(streaming=True, continuation=True, cancellation=True)

    async def respond_permission(self, task_id: str, request_id, option_id: str):
        client = self.clients.get(task_id)
        if client is None:
            raise AcpError("Task has no active ACP session")
        await client.respond_permission(request_id, option_id)

    async def run(self, request):
        from delegraft.core import AgentEvent

        if request.task_id in self.clients:
            raise AcpError("Task already has an active ACP client")
        client = await AcpTransport.start(
            self.executable, request.workspace, env=self.environment
        )
        self.clients[request.task_id] = client
        session_id = None
        prompt = None
        waiters = set()
        try:
            async with asyncio.timeout(self.timeout):
                await client.initialize()
                if request.session_id:
                    await client.load_session(request.workspace, request.session_id)
                    session_id = request.session_id
                else:
                    created = await client.new_session(request.workspace)
                    session_id = (
                        created.get("sessionId") if isinstance(created, dict) else None
                    )
                if not isinstance(session_id, str) or not session_id:
                    raise AcpError("ACP session ID missing")
                yield AgentEvent("session", {"sessionID": session_id})
                await client.request(
                    "session/set_config_option",
                    {
                        "sessionId": session_id,
                        "configId": "model",
                        "value": request.model,
                    },
                )
                prompt = asyncio.create_task(
                    client.request(
                        "session/prompt",
                        {
                            "sessionId": session_id,
                            "prompt": [{"type": "text", "text": request.prompt}],
                        },
                        timeout=self.timeout,
                    )
                )
                update = asyncio.create_task(client.updates.get())
                permission = asyncio.create_task(client.permissions.get())
                waiters.update((update, permission))
                while True:
                    done, _ = await asyncio.wait(
                        (prompt, update, permission),
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if permission in done:
                        item = permission.result()
                        params = item["params"]
                        yield AgentEvent(
                            "permission_request",
                            {
                                "request_id": item["request_id"],
                                "options": params.get("options", []),
                                "toolCall": params.get("toolCall", {}),
                            },
                        )
                        waiters.discard(permission)
                        permission = asyncio.create_task(client.permissions.get())
                        waiters.add(permission)
                    if update in done:
                        item = update.result()
                        detail = item.get("update", {})
                        kind = (
                            detail.get("sessionUpdate")
                            if isinstance(detail, dict)
                            else None
                        )
                        yield AgentEvent(
                            "acp_update",
                            {
                                "update_type": kind
                                if isinstance(kind, str)
                                else "unknown"
                            },
                        )
                        waiters.discard(update)
                        update = asyncio.create_task(client.updates.get())
                        waiters.add(update)
                    if prompt in done:
                        result = prompt.result()
                        if (
                            not isinstance(result, dict)
                            or result.get("stopReason") != "end_turn"
                        ):
                            raise AcpError("ACP prompt did not finish normally")
                        break
        except (asyncio.CancelledError, TimeoutError):
            if session_id:
                try:
                    await asyncio.wait_for(client.cancel_session(session_id), 2)
                    if prompt is not None and not prompt.done():
                        try:
                            await asyncio.wait_for(asyncio.shield(prompt), 2)
                        except (AcpError, TimeoutError):
                            pass
                except (AcpError, OSError, TimeoutError):
                    pass
            raise
        finally:
            if prompt is not None and not prompt.done():
                prompt.cancel()
            for waiter in waiters:
                waiter.cancel()
            await asyncio.gather(
                *waiters,
                *([prompt] if prompt is not None else []),
                return_exceptions=True,
            )
            self.clients.pop(request.task_id, None)
            await client.close()
