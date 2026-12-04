import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from delegraft.cli import main


class TrustedCliTests(unittest.TestCase):
    def test_explicit_opt_in_configures_single_project(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            worktrees = root / 'worktrees'
            worktrees.mkdir()
            verifier = root / 'verify.py'
            verifier.write_text('pass')
            args = ['delegraft', 'mcp', 'serve', '--trusted-local', '--project', str(repo),
                    '--worktrees', str(worktrees), '--verifier', str(verifier), '--opencode', sys.executable]
            with patch.object(sys, 'argv', args), patch('delegraft.mcp_server.serve') as serve:
                main()
            settings = serve.call_args.args[0]
            self.assertEqual(settings['repo'], repo)
            self.assertEqual(settings['verification'][-1], str(verifier))

    def test_no_opt_in_defaults_to_observe(self):
        with patch.object(sys, 'argv', ['delegraft', 'mcp', 'serve']), patch('delegraft.mcp_server.serve') as serve:
            main()
        self.assertIsNone(serve.call_args.args[0])
