"""Execution profile contract; only observe is currently available to MCP."""
from enum import StrEnum


class ExecutionProfile(StrEnum):
    OBSERVE = 'observe'
    EXPERIMENTAL = 'experimental'
    SANDBOXED = 'sandboxed'


def require_execution(profile: ExecutionProfile, *, backend_verified: bool, project_allowed: bool):
    if profile == ExecutionProfile.OBSERVE:
        raise PermissionError('Observe profile does not permit worker execution')
    if not backend_verified or not project_allowed:
        raise PermissionError('Verified isolation backend and allowed project are required')
