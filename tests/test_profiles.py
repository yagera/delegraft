import unittest
from delegraft.profiles import ExecutionProfile, require_execution


class ProfileTests(unittest.TestCase):
    def test_observe_never_executes(self):
        with self.assertRaises(PermissionError):
            require_execution(ExecutionProfile.OBSERVE, backend_verified=True, project_allowed=True)

    def test_unverified_or_unapproved_rejected(self):
        for profile in (ExecutionProfile.EXPERIMENTAL, ExecutionProfile.SANDBOXED):
            with self.subTest(profile=profile), self.assertRaises(PermissionError):
                require_execution(profile, backend_verified=False, project_allowed=True)
            with self.assertRaises(PermissionError):
                require_execution(profile, backend_verified=True, project_allowed=False)

    def test_native_requires_explicit_consent_and_verified_policy(self):
        for consent, policy, allowed in ((False, True, True), (True, False, True), (True, True, False)):
            with self.assertRaises(PermissionError):
                require_execution(ExecutionProfile.NATIVE, backend_verified=False, project_allowed=allowed,
                                  native_consent=consent, client_policy_verified=policy)
        require_execution(ExecutionProfile.NATIVE, backend_verified=False, project_allowed=True,
                          native_consent=True, client_policy_verified=True)

    def test_trusted_local_requires_explicit_consent_and_project(self):
        with self.assertRaises(PermissionError):
            require_execution(ExecutionProfile.TRUSTED_LOCAL, backend_verified=False, project_allowed=False,
                              trusted_local_consent=True)
        with self.assertRaises(PermissionError):
            require_execution(ExecutionProfile.TRUSTED_LOCAL, backend_verified=False, project_allowed=True,
                              trusted_local_consent=False)
        require_execution(ExecutionProfile.TRUSTED_LOCAL, backend_verified=False, project_allowed=True,
                          trusted_local_consent=True)
