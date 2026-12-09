"""Conservative opt-in editing of a user-selected Codex TOML file."""

import hashlib
import json
import os
import re
import stat
import tempfile
import tomllib
import uuid
from pathlib import Path

from delegraft.platform.contracts import PlatformSecurityError
from delegraft.platform.factory import get_file_security
from delegraft.state import StateSecurityError, prepare_state_directory


class ConnectionError(ValueError):
    """The selected configuration cannot be edited without risking user data."""


_BEGIN = "# BEGIN DELEGRAFT MANAGED "
_END = "# END DELEGRAFT MANAGED\n"
_PATTERN = re.compile(
    r"(?m)^# BEGIN DELEGRAFT MANAGED ([0-9a-f]{64})\n(.*?)^# END DELEGRAFT MANAGED\n",
    re.S,
)


def _read(path: Path):
    security = get_file_security()
    try:
        security.check_directory(path.parent)
    except PlatformSecurityError as exc:
        raise ConnectionError(
            "Configuration directory must be owned and not group/world writable"
        ) from exc
    if path.is_symlink():
        raise ConnectionError("Refusing symlinked configuration")
    if not path.exists():
        return "", None
    info = path.stat()
    if not security.private_regular_file(path) or info.st_size > 1024 * 1024:
        raise ConnectionError("Unsafe or oversized configuration")
    text = path.read_text(encoding="utf-8")
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConnectionError("Invalid TOML configuration") from exc
    return text, info


def _managed(text: str):
    matches = list(_PATTERN.finditer(text))
    if (
        text.count(_BEGIN) != len(matches)
        or text.count(_END) != len(matches)
        or len(matches) > 1
    ):
        raise ConnectionError("Managed block is malformed or duplicated")
    if not matches:
        return None
    match = matches[0]
    if hashlib.sha256(match.group(2).encode()).hexdigest() != match.group(1):
        raise ConnectionError("Managed block was edited; refusing to overwrite it")
    return match


def _write(path: Path, original: str, info, updated: str):
    try:
        tomllib.loads(updated)
    except tomllib.TOMLDecodeError as exc:
        raise ConnectionError("Resulting configuration would be invalid") from exc
    backup = None
    if info is not None:
        if path.is_symlink():
            raise ConnectionError("Configuration changed to a symlink")
        current = path.stat()
        if (current.st_ino, current.st_mtime_ns, current.st_size) != (
            info.st_ino,
            info.st_mtime_ns,
            info.st_size,
        ) or path.read_text(encoding="utf-8") != original:
            raise ConnectionError("Configuration changed concurrently")
        backup = path.with_name(path.name + ".delegraft-backup-" + uuid.uuid4().hex)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(backup, flags, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(original)
        get_file_security().secure_file(backup)
    fd, temporary = tempfile.mkstemp(prefix=".delegraft-", dir=path.parent)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, stat.S_IMODE(info.st_mode) if info else 0o600)
        else:
            os.chmod(temporary, stat.S_IMODE(info.st_mode) if info else 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if info is None:
            try:
                os.link(temporary, path)
            except FileExistsError as exc:
                raise ConnectionError("Configuration appeared concurrently") from exc
        else:
            if path.is_symlink():
                raise ConnectionError("Configuration changed to a symlink")
            current = path.stat()
            if (current.st_ino, current.st_mtime_ns, current.st_size) != (
                info.st_ino,
                info.st_mtime_ns,
                info.st_size,
            ) or path.read_text(encoding="utf-8") != original:
                raise ConnectionError("Configuration changed concurrently")
            os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return str(backup) if backup else None


def connect(
    path: Path, executable: Path, state_dir: Path, *, confirm: bool = False
) -> dict:
    text, info = _read(path)
    match = _managed(text)
    parsed = tomllib.loads(text)
    servers = parsed.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ConnectionError("Existing MCP configuration is not a table")
    if not executable.is_absolute() or not state_dir.is_absolute():
        raise ConnectionError("Executable and state directory must be absolute")
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ConnectionError("Delegraft executable is not executable")
    try:
        prepare_state_directory(state_dir, create=False)
    except (StateSecurityError, OSError) as exc:
        raise ConnectionError("State directory must be owned and private") from exc
    body = (
        "[mcp_servers.delegraft]\ncommand = "
        + json.dumps(str(executable))
        + '\nargs = ["mcp", "serve"]\nenv = { DELEGRAFT_STATE_DIR = '
        + json.dumps(str(state_dir))
        + " }\n"
    )
    block = _BEGIN + hashlib.sha256(body.encode()).hexdigest() + "\n" + body + _END
    if match:
        if match.group(0) != block:
            raise ConnectionError("Existing Delegraft configuration differs")
        return {"status": "already_connected", "changed": False}
    if "delegraft" in servers:
        raise ConnectionError(
            "Existing Delegraft server is not managed by this command"
        )
    updated = text + ("" if not text or text.endswith("\n") else "\n") + block
    result = {
        "status": "connected" if confirm else "preview",
        "changed": bool(confirm),
        "profile": "observe",
        "config": str(path),
        "managed_section": body,
    }
    if confirm:
        result["backup"] = _write(path, text, info, updated)
    return result


def disconnect(path: Path, *, confirm: bool = False) -> dict:
    text, info = _read(path)
    match = _managed(text)
    if match is None:
        servers = tomllib.loads(text).get("mcp_servers", {})
        if not isinstance(servers, dict):
            raise ConnectionError("Existing MCP configuration is not a table")
        if "delegraft" in servers:
            raise ConnectionError(
                "Existing Delegraft server is not managed by this command"
            )
        return {"status": "already_disconnected", "changed": False}
    updated = text[: match.start()] + text[match.end() :]
    result = {
        "status": "disconnected" if confirm else "preview",
        "changed": bool(confirm),
        "config": str(path),
    }
    if confirm:
        result["backup"] = _write(path, text, info, updated)
    return result
