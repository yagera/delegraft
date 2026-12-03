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
