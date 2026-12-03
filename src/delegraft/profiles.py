"""Execution profile contract; only observe is currently available to MCP."""
from enum import StrEnum


class ExecutionProfile(StrEnum):
    OBSERVE = 'observe'
    TRUSTED_LOCAL = 'trusted_local'
    NATIVE = 'native'
    EXPERIMENTAL = 'experimental'
    SANDBOXED = 'sandboxed'


def require_execution(profile: ExecutionProfile, *, backend_verified: bool, project_allowed: bool,
                      native_consent: bool = False, client_policy_verified: bool = False):
    if profile == ExecutionProfile.OBSERVE:
        raise PermissionError('Observe profile does not permit worker execution')
    if profile == ExecutionProfile.NATIVE:
        if not native_consent or not client_policy_verified or not project_allowed:
            raise PermissionError('Native execution requires explicit consent, an allowed project and verified client policy')
        return
    if not backend_verified or not project_allowed:
        raise PermissionError('Verified isolation backend and allowed project are required')
