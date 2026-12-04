import subprocess
import tempfile
import unittest
from pathlib import Path

from delegraft.workspace import WorkspaceError, changes, create_workspace


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class WorkspaceTests(unittest.TestCase):
    def test_isolation_changes_and_dirty_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            git(repo, 'init', '-q')
            (repo / 'file.txt').write_text('before\n')
            git(repo, 'add', 'file.txt')
            git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            workspace = create_workspace(repo, root)
            (workspace.path / 'file.txt').write_text('after\n')
            (workspace.path / 'new.txt').write_text('new\n')
            diff, files = changes(workspace)
            self.assertIn(b'+after', diff)
            self.assertIn(b'+new', diff)
            self.assertEqual(set(files), {'file.txt', 'new.txt'})
            self.assertEqual((repo / 'file.txt').read_text(), 'before\n')
            (repo / 'dirty').write_text('x')
            with self.assertRaises(WorkspaceError):
                create_workspace(repo, root)

    def test_invalid_repo(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(WorkspaceError):
                create_workspace(Path(directory), Path(directory).parent)

    def test_cleanup_refuses_changes_and_removes_only_clean_worktree(self):
        from delegraft.workspace import remove_workspace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            git(repo, 'init', '-q')
            (repo / 'file').write_text('before')
            git(repo, 'add', 'file')
            git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
            workspace = create_workspace(repo, root)
            (workspace.path / 'file').write_text('changed')
            with self.assertRaises(WorkspaceError):
                remove_workspace(repo, root, workspace)
            self.assertTrue(workspace.path.exists())
            (workspace.path / 'file').write_text('before')
            with self.assertRaises(WorkspaceError):
                remove_workspace(repo, repo, workspace)
            remove_workspace(repo, root, workspace)
            self.assertFalse(workspace.path.exists())
            self.assertEqual((repo / 'file').read_text(), 'before')
