import unittest
from delegraft.security import SensitiveDataError, require_no_known_secrets


class SecretTests(unittest.TestCase):
    def test_detects_patterns_without_echoing_content(self):
        content = b'+api_key = "synthetic-example-value"\n'
        with self.assertRaises(SensitiveDataError) as error:
            require_no_known_secrets(content)
        self.assertNotIn('synthetic-example-value', str(error.exception))
        with self.assertRaises(SensitiveDataError):
            require_no_known_secrets(b'+-----BEGIN OPENSSH PRIVATE KEY-----')

    def test_regular_diff(self):
        require_no_known_secrets(b'+return value.strip().title()\n')
