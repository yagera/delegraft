"""Execution profile contract; protected profiles fail closed."""
from enum import StrEnum


class ExecutionProfile(StrEnum):
    OBSERVE = 'observe'
    TRUSTED_LOCAL = 'trusted_local'
    NATIVE = 'native'
    EXPERIMENTAL = 'experimental'
    SANDBOXED = 'sandboxed'


def require_execution(profile: ExecutionProfile, *, backend_verified: bool, project_allowed: bool,
                      native_consent: bool = False, client_policy_verified: bool = False,
                      trusted_local_consent: bool = False):
    """Raise PermissionError unless the selected profile permits execution.

    Trusted Local is deliberately not an OS sandbox and therefore requires an
    explicit per-project opt-in. It does not require a verified isolation
    backend, but it does not claim one either. Native, experimental and
    sandboxed execution retain their stricter gates.
    """
    if profile == ExecutionProfile.OBSERVE:
        raise PermissionError('Observe profile does not permit worker execution')
    if profile == ExecutionProfile.TRUSTED_LOCAL:
        if not trusted_local_consent or not project_allowed:
            raise PermissionError('Trusted Local requires explicit consent and an allowed project')
        return
    if profile == ExecutionProfile.NATIVE:
        if not native_consent or not client_policy_verified or not project_allowed:
            raise PermissionError('Native execution requires explicit consent, an allowed project and verified client policy')
        return
    if profile == ExecutionProfile.EXPERIMENTAL:
        if not backend_verified or not project_allowed:
            raise PermissionError('Experimental execution requires a verified backend and an allowed project')
        return
    if profile == ExecutionProfile.SANDBOXED:
        if not backend_verified or not project_allowed:
            raise PermissionError('Sandboxed execution requires a verified backend and an allowed project')
        return
    raise PermissionError('Unknown execution profile')
