"""A per-execution cgroup v2 lease for experimental local isolation."""
import os
import time
import uuid
from pathlib import Path


class CgroupUnavailable(Exception):
    """An owned cgroup v2 execution lease could not be established."""


class CgroupLease:
    def __init__(self, path: Path):
        self.path = path

    @classmethod
    def create(cls):
        try:
            entries = Path('/proc/self/cgroup').read_text().splitlines()
            relative = next(line[3:] for line in entries if line.startswith('0::/'))
            root = Path('/sys/fs/cgroup').resolve(strict=True)
            current = (root / relative.lstrip('/')).resolve(strict=True)
            if root != current and root not in current.parents:
                raise CgroupUnavailable('Invalid current cgroup path')
            if not (current / 'cgroup.controllers').exists():
                raise CgroupUnavailable('cgroup v2 is unavailable')
            child = current / ('delegraft-' + uuid.uuid4().hex)
            child.mkdir(mode=0o700)
            if not (child / 'cgroup.kill').exists():
                child.rmdir()
                raise CgroupUnavailable('cgroup.kill is unavailable')
            return cls(child)
        except (OSError, StopIteration) as exc:
            raise CgroupUnavailable('Cannot create an owned cgroup v2 lease') from exc

    def close(self):
        try:
            (self.path / 'cgroup.kill').write_text('1')
            for _ in range(100):
                if 'populated 0' in (self.path / 'cgroup.events').read_text():
                    break
                time.sleep(.02)
            self.path.rmdir()
        except OSError as exc:
            raise CgroupUnavailable('Could not terminate or remove owned cgroup') from exc
