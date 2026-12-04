"""A per-execution cgroup v2 lease for experimental local isolation."""
import json
import os
import re
import stat
import time
import uuid
from pathlib import Path


class CgroupUnavailable(Exception):
    """An owned cgroup v2 execution lease could not be established."""


class CgroupLease:
    def __init__(self, path: Path, group_inode: int, marker: Path | None = None, marker_inode: int | None = None):
        self.path = path
        self.group_inode = group_inode
        self.marker = marker
        self.marker_inode = marker_inode

    @classmethod
    def create(cls, state_dir: Path | None = None):
        try:
            entries = Path('/proc/self/cgroup').read_text().splitlines()
            relative = next(line[3:] for line in entries if line.startswith('0::/'))
            root = Path('/sys/fs/cgroup').resolve(strict=True)
            current = (root / relative.lstrip('/')).resolve(strict=True)
            if root != current and root not in current.parents:
                raise CgroupUnavailable('Invalid current cgroup path')
            if not (current / 'cgroup.controllers').exists():
                raise CgroupUnavailable('cgroup v2 is unavailable')
            identifier = uuid.uuid4().hex
            child = current / ('delegraft-' + identifier)
            child.mkdir(mode=0o700)
            if not (child / 'cgroup.kill').exists():
                child.rmdir()
                raise CgroupUnavailable('cgroup.kill is unavailable')
            group_inode = child.stat().st_ino
            marker = None
            marker_created = False
            if state_dir is not None:
                try:
                    directory = _ledger_dir(state_dir, create=True)
                    marker = directory / (identifier + '.json')
                    record = {'id': identifier, 'path': str(child), 'inode': group_inode}
                    fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                    marker_created = True
                    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                        json.dump(record, stream)
                        stream.flush()
                        os.fsync(stream.fileno())
                except BaseException:
                    if marker_created and marker is not None:
                        marker.unlink(missing_ok=True)
                    child.rmdir()
                    raise
            return cls(child, group_inode, marker, marker.lstat().st_ino if marker else None)
        except (OSError, StopIteration) as exc:
            raise CgroupUnavailable('Cannot create an owned cgroup v2 lease') from exc

    def close(self):
        try:
            root = Path('/sys/fs/cgroup').resolve(strict=True)
            if (self.path.is_symlink() or root not in self.path.parents
                    or not re.fullmatch(r'delegraft-[0-9a-f]{32}', self.path.name)
                    or self.path.resolve(strict=True) != self.path
                    or self.path.stat().st_ino != self.group_inode):
                raise CgroupUnavailable('Cgroup identity changed; refusing termination')
            (self.path / 'cgroup.kill').write_text('1')
            for _ in range(100):
                if 'populated 0' in (self.path / 'cgroup.events').read_text():
                    break
                time.sleep(.02)
            self.path.rmdir()
            if self.marker is not None:
                try:
                    info = self.marker.lstat()
                    if stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and info.st_ino == self.marker_inode:
                        self.marker.unlink()
                except FileNotFoundError:
                    pass
        except OSError as exc:
            raise CgroupUnavailable('Could not terminate or remove owned cgroup') from exc


def _ledger_dir(state_dir: Path, *, create: bool) -> Path:
    info = state_dir.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise CgroupUnavailable('State directory must be private and owned')
    directory = state_dir / 'cgroup-leases'
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    if directory.exists() or directory.is_symlink():
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise CgroupUnavailable('Lease directory must be private and owned')
    return directory


def inspect_leases(state_dir: Path) -> list[dict] | None:
    """Inspect recorded leases without killing or modifying any process."""
    directory = _ledger_dir(state_dir, create=False)
    if not directory.exists():
        return None
    root = Path('/sys/fs/cgroup').resolve(strict=True)
    results = []
    for marker in sorted(directory.iterdir()):
        if not re.fullmatch(r'[0-9a-f]{32}\.json', marker.name):
            continue
        identifier = marker.stem
        try:
            fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'r', encoding='utf-8') as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_size > 4096:
                    raise ValueError('Unsafe marker')
                record = json.loads(stream.read(4097))
            group = Path(record['path'])
            if (record['id'] != identifier or not group.is_absolute() or '..' in group.parts
                    or root not in group.parents or group.name != 'delegraft-' + identifier or group.is_symlink()):
                raise ValueError('Invalid record')
            if not group.exists():
                results.append({'id': identifier, 'status': 'missing'})
                continue
            resolved = group.resolve(strict=True)
            if root not in resolved.parents or resolved.stat().st_ino != record['inode']:
                raise ValueError('Cgroup identity mismatch')
            populated = 'populated 1' in (resolved / 'cgroup.events').read_text()
            count = len((resolved / 'cgroup.procs').read_text().split())
            results.append({'id': identifier, 'status': 'populated' if populated else 'empty',
                            'direct_process_count': count})
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            results.append({'id': identifier, 'status': 'invalid'})
    return results
