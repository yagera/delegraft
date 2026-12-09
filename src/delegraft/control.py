"""Private local cancellation channel to the process holding the state lock."""
import asyncio
import errno
import json
import os
import re
import socket
import stat
from pathlib import Path

from delegraft.platform.factory import get_local_ipc


class ControlError(Exception):
    """The local control channel is unavailable or unsafe."""


def _socket_path(state_dir: Path) -> Path:
    info = state_dir.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ControlError('State directory must be owned by this user and private')
    return state_dir / 'control.sock'


async def start_control(state_dir: Path, manager):
    if not get_local_ipc().available():
        raise ControlError('Local cancellation IPC is unavailable on this platform')
    endpoint = _socket_path(state_dir)
    if endpoint.exists() or endpoint.is_symlink():
        info = endpoint.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
            raise ControlError('Refusing to replace unsafe control path')
        probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            probe.settimeout(.2)
            error = probe.connect_ex(str(endpoint))
            if error == 0:
                raise ControlError('Control endpoint already active')
            if error not in (errno.ECONNREFUSED, errno.ENOENT):
                raise ControlError('Cannot establish whether control endpoint is stale')
        finally:
            probe.close()
        endpoint.unlink()

    async def handle(reader, writer):
        try:
            raw = await asyncio.wait_for(reader.readline(), 3)
            request = json.loads(raw)
            task_id = request.get('task_id') if isinstance(request, dict) else None
            if not isinstance(request, dict) or request.get('operation') != 'cancel' or not isinstance(task_id, str) or not re.fullmatch(r'[0-9a-f]{32}', task_id):
                result = {'error': 'invalid_request'}
            else:
                try:
                    await manager.cancel(task_id)
                    result = {'task_id': task_id, 'state': manager.store.state(task_id).value}
                except KeyError:
                    result = {'error': 'not_found_or_not_running'}
            writer.write((json.dumps(result) + '\n').encode())
            await writer.drain()
        except (ValueError, TypeError, asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_unix_server(handle, path=str(endpoint), limit=4096)
    os.chmod(endpoint, 0o600)
    return server, endpoint, endpoint.lstat().st_ino


async def close_control(server, endpoint: Path, inode: int):
    server.close()
    await server.wait_closed()
    try:
        info = endpoint.lstat()
        if stat.S_ISSOCK(info.st_mode) and info.st_ino == inode and info.st_uid == os.geteuid():
            endpoint.unlink()
    except FileNotFoundError:
        pass


async def cancel_task(state_dir: Path, task_id: str) -> dict:
    if not get_local_ipc().available():
        raise ControlError('Local cancellation IPC is unavailable on this platform')
    if not re.fullmatch(r'[0-9a-f]{32}', task_id):
        raise ControlError('Invalid task ID')
    endpoint = _socket_path(state_dir)
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_unix_connection(str(endpoint), limit=4096), 3)
        try:
            writer.write((json.dumps({'operation': 'cancel', 'task_id': task_id}) + '\n').encode())
            await writer.drain()
            return json.loads(await asyncio.wait_for(reader.readline(), 10))
        finally:
            writer.close()
            await writer.wait_closed()
    except (OSError, ValueError, asyncio.TimeoutError) as exc:
        raise ControlError('Owning server control channel unavailable') from exc
