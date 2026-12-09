"""Platform abstraction layer.

The core imports these helpers instead of importing POSIX-only modules. The
concrete backend is selected by capability detection in ``factory.py``.
"""

from delegraft.platform.capabilities import PlatformCapabilities, detect_capabilities
from delegraft.platform.contracts import PlatformSecurityError
from delegraft.platform.paths import (
    cache_dir,
    config_dir,
    default_state_dir,
    log_dir,
    temp_dir,
)

__all__ = [
    "PlatformCapabilities",
    "PlatformSecurityError",
    "cache_dir",
    "config_dir",
    "default_state_dir",
    "detect_capabilities",
    "log_dir",
    "temp_dir",
]
