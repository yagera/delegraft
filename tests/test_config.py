import tempfile
import unittest
from pathlib import Path
from delegraft.config import load_agent


class ConfigTests(unittest.TestCase):
    def test_precedence_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            user = Path(directory) / 'user.toml'
            project = Path(directory) / 'project.toml'
            user.write_text('[agent]\nmodel = "user"\ntimeout_seconds = 20\n')
            project.write_text('[agent]\nmodel = "project"\n')
            result = load_agent(user, project, {'model': 'override'})
            self.assertEqual(result.model, 'override')
            self.assertEqual(result.timeout_seconds, 20)
            with self.assertRaises(ValueError):
                load_agent(overrides={'timeout_seconds': 0})
