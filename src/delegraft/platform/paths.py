"""Portable user paths, respecting explicit Delegraft and standard platform env."""

import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


def _env_path(name: str) -> Path | None:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else None


def _base() -> Path:
    return Path.home()


def default_state_dir() -> Path:
    override = _env_path("DELEGRAFT_STATE_DIR")
    if override is not None:
        return override
    if sys.platform == "darwin":
        return _base() / "Library" / "Application Support" / "Delegraft"
    if os.name == "nt":
        return (
            Path(os.environ.get("LOCALAPPDATA", str(_base() / "AppData" / "Local")))
            / "Delegraft"
        )
    return _env_path("XDG_STATE_HOME") or _base() / ".local" / "state" / "delegraft"


def config_dir() -> Path:
    override = _env_path("DELEGRAFT_CONFIG_DIR")
    if override is not None:
        return override
    if sys.platform == "darwin":
        return _base() / "Library" / "Application Support" / "Delegraft"
    if os.name == "nt":
        return (
            Path(os.environ.get("APPDATA", str(_base() / "AppData" / "Roaming")))
            / "Delegraft"
        )
    return _env_path("XDG_CONFIG_HOME") or _base() / ".config" / "delegraft"


def cache_dir() -> Path:
    override = _env_path("DELEGRAFT_CACHE_DIR")
    if override is not None:
        return override
    if sys.platform == "darwin":
        return _base() / "Library" / "Caches" / "Delegraft"
    if os.name == "nt":
        return (
            Path(os.environ.get("LOCALAPPDATA", str(_base() / "AppData" / "Local")))
            / "Delegraft"
            / "Cache"
        )
    return _env_path("XDG_CACHE_HOME") or _base() / ".cache" / "delegraft"


def log_dir() -> Path:
    override = _env_path("DELEGRAFT_LOG_DIR")
    if override is not None:
        return override
    if sys.platform == "darwin":
        return _base() / "Library" / "Logs" / "Delegraft"
    return default_state_dir() / "logs"


def temp_dir() -> Path:
    return Path(tempfile.gettempdir())


@dataclass(frozen=True)
class PlatformPaths:
    home: Path
    state: Path
    config: Path
    cache: Path
    logs: Path
    temp: Path

    @classmethod
    def current(cls) -> "PlatformPaths":
        return cls(
            home=_base(),
            state=default_state_dir(),
            config=config_dir(),
            cache=cache_dir(),
            logs=log_dir(),
            temp=temp_dir(),
        )
