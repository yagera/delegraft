import tempfile
import unittest
from pathlib import Path
from delegraft.ownership import OwnerLock, OwnershipError


class OwnershipTests(unittest.TestCase):
    def test_exclusive_and_released(self):
        with tempfile.TemporaryDirectory() as directory:
            filename = Path(directory) / 'owner.lock'
            first = OwnerLock(filename)
            second = OwnerLock(filename)
            first.acquire()
            with self.assertRaises(OwnershipError):
                second.acquire()
            first.close()
            second.acquire()
            second.close()
