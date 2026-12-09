"""A per-execution cgroup v2 lease for experimental local isolation."""

import json
import os
import re
import stat
import sys
import time
import uuid
from pathlib import Path


class CgroupUnavailable(Exception):
    """An owned cgroup v2 execution lease could not be established."""


def _process_start(pid: int) -> str | None:
    """Return the kernel start time for a process, when /proc is available."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    except (OSError, UnicodeError):
        return None
    _, separator, remainder = text.rpartition(")")
    if not separator:
        return None
    fields = remainder.split()
    # state is field 3, so starttime (field 22) is index 19 after comm.
    return fields[19] if len(fields) > 19 else None


def _record(identifier: str, child: Path, inode: int | None, state: str) -> dict:
    return {
        "id": identifier,
        "path": str(child),
        "inode": inode,
        "state": state,
        "owner_pid": os.getpid(),
        "owner_start": _process_start(os.getpid()),
    }


def _write_marker(marker: Path, record: dict, *, replace: bool) -> None:
    temporary = marker.parent / ("." + marker.name + ".tmp-" + uuid.uuid4().hex)
    descriptor = os.open(
        temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(record, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, marker)
        else:
            os.link(temporary, marker)
            os.unlink(temporary)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


class CgroupLease:
    def __init__(
        self,
        path: Path,
        group_inode: int,
        marker: Path | None = None,
        marker_inode: int | None = None,
        identifier: str | None = None,
    ):
        self.path = path
        self.group_inode = group_inode
        self.marker = marker
        self.marker_inode = marker_inode
        self.identifier = identifier

    @classmethod
    def create(cls, state_dir: Path | None = None):
        if not sys.platform.startswith("linux"):
            raise CgroupUnavailable("cgroup v2 containment is Linux-only")
        child = None
        marker = None
        marker_created = False
        identifier = uuid.uuid4().hex
        label = "delegraft-" + identifier
        try:
            entries = Path("/proc/self/cgroup").read_text().splitlines()
            relative = next(line[3:] for line in entries if line.startswith("0::/"))
            root = Path("/sys/fs/cgroup").resolve(strict=True)
            current = (root / relative.lstrip("/")).resolve(strict=True)
            if root != current and root not in current.parents:
                raise CgroupUnavailable("Invalid current cgroup path")
            if not (current / "cgroup.controllers").exists():
                raise CgroupUnavailable("cgroup v2 is unavailable")
            child = current / label
            if state_dir is not None:
                directory = _ledger_dir(state_dir, create=True)
                marker = directory / (identifier + ".json")
                # Record the intent before creating the cgroup so a crash leaves
                # an inspectable, non-reusable identifier.
                _write_marker(
                    marker, _record(identifier, child, None, "creating"), replace=False
                )
                marker_created = True
            child.mkdir(mode=0o700)
            if not (child / "cgroup.kill").exists():
                raise CgroupUnavailable("cgroup.kill is unavailable")
            group_inode = child.stat().st_ino
            marker_inode = None
            if marker is not None:
                _write_marker(
                    marker,
                    _record(identifier, child, group_inode, "active"),
                    replace=True,
                )
                marker_inode = marker.lstat().st_ino
            return cls(child, group_inode, marker, marker_inode, identifier)
        except (OSError, StopIteration) as exc:
            if marker_created and marker is not None:
                marker.unlink(missing_ok=True)
            if child is not None:
                try:
                    child.rmdir()
                except OSError:
                    pass
            raise CgroupUnavailable("Cannot create an owned cgroup v2 lease") from exc
        except CgroupUnavailable:
            if marker_created and marker is not None:
                marker.unlink(missing_ok=True)
            if child is not None:
                try:
                    child.rmdir()
                except OSError:
                    pass
            raise

    def close(self):
        try:
            root = Path("/sys/fs/cgroup").resolve(strict=True)
            if (
                self.path.is_symlink()
                or root not in self.path.parents
                or not re.fullmatch(r"delegraft-[0-9a-f]{32}", self.path.name)
                or self.path.resolve(strict=True) != self.path
                or self.path.stat().st_ino != self.group_inode
            ):
                raise CgroupUnavailable("Cgroup identity changed; refusing termination")
            (self.path / "cgroup.kill").write_text("1")
            for _ in range(100):
                if "populated 0" in (self.path / "cgroup.events").read_text():
                    break
                time.sleep(0.02)
            self.path.rmdir()
            if self.marker is not None:
                try:
                    info = self.marker.lstat()
                    if (
                        stat.S_ISREG(info.st_mode)
                        and info.st_uid == os.geteuid()
                        and info.st_ino == self.marker_inode
                    ):
                        self.marker.unlink()
                except FileNotFoundError:
                    pass
        except OSError as exc:
            raise CgroupUnavailable(
                "Could not terminate or remove owned cgroup"
            ) from exc


def _ledger_dir(state_dir: Path, *, create: bool) -> Path:
    info = state_dir.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
    ):
        raise CgroupUnavailable("State directory must be private and owned")
    directory = state_dir / "cgroup-leases"
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    if directory.exists() or directory.is_symlink():
        info = directory.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
        ):
            raise CgroupUnavailable("Lease directory must be private and owned")
    return directory


def _read_marker(marker: Path) -> dict | None:
    try:
        fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "r", encoding="utf-8") as stream:
            info = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or info.st_size > 4096
            ):
                return None
            return json.loads(stream.read(4097))
    except (OSError, ValueError, TypeError):
        return None


def inspect_leases(state_dir: Path) -> list[dict] | None:
    """Inspect recorded leases without killing or modifying any process."""
    if not sys.platform.startswith("linux"):
        raise CgroupUnavailable("cgroup v2 containment is Linux-only")
    directory = _ledger_dir(state_dir, create=False)
    if not directory.exists():
        return None
    root = Path("/sys/fs/cgroup").resolve(strict=True)
    results = []
    for marker in sorted(directory.iterdir()):
        if not re.fullmatch(r"[0-9a-f]{32}\.json", marker.name):
            continue
        identifier = marker.stem
        try:
            record = _read_marker(marker)
            if not isinstance(record, dict):
                raise ValueError("Unsafe marker")
            group = Path(record["path"])
            if (
                record["id"] != identifier
                or not group.is_absolute()
                or ".." in group.parts
                or root not in group.parents
                or group.name != "delegraft-" + identifier
                or group.is_symlink()
            ):
                raise ValueError("Invalid record")
            if not group.exists():
                results.append({"id": identifier, "status": "missing"})
                continue
            resolved = group.resolve(strict=True)
            if (
                root not in resolved.parents
                or resolved.stat().st_ino != record["inode"]
            ):
                raise ValueError("Cgroup identity mismatch")
            populated = "populated 1" in (resolved / "cgroup.events").read_text()
            count = len((resolved / "cgroup.procs").read_text().split())
            results.append(
                {
                    "id": identifier,
                    "status": "populated" if populated else "empty",
                    "direct_process_count": count,
                }
            )
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            results.append({"id": identifier, "status": "invalid"})
    return results


def _owner_is_active(record: dict) -> bool:
    pid = record.get("owner_pid")
    start = record.get("owner_start")
    if type(pid) is not int or pid <= 0:
        return True
    if pid == os.getpid():
        return True
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    except (OSError, UnicodeError):
        return False
    _, separator, remainder = text.rpartition(")")
    if not separator:
        return False
    fields = remainder.split()
    if not fields or fields[0] == "Z":
        return False
    current = _process_start(pid)
    if current is None or start is None:
        return True
    return str(start) == current


def recover_leases(state_dir: Path) -> list[dict]:
    """Kill and remove stale Delegraft-owned cgroups after an owner crash.

    Only records that match a Delegraft identifier, cgroup path, inode and an
    inactive recorded owner are acted upon. Invalid or ambiguous records are
    reported and left untouched.
    """
    if not sys.platform.startswith("linux"):
        return []
    try:
        directory = _ledger_dir(state_dir, create=False)
    except FileNotFoundError:
        return []
    if not directory.exists():
        return []
    root = Path("/sys/fs/cgroup").resolve(strict=True)
    results = []
    for marker in sorted(directory.iterdir()):
        if not re.fullmatch(r"[0-9a-f]{32}\.json", marker.name):
            continue
        identifier = marker.stem
        record = _read_marker(marker)
        try:
            if not isinstance(record, dict):
                raise ValueError("Unsafe marker")
            state = record.get("state", "active")
            group = Path(record["path"])
            if (
                state not in {"active", "creating"}
                or record.get("id") != identifier
                or not group.is_absolute()
                or ".." in group.parts
                or root not in group.parents
                or group.name != "delegraft-" + identifier
                or group.is_symlink()
            ):
                raise ValueError("Invalid record")
            if not group.exists():
                marker.unlink(missing_ok=True)
                results.append({"id": identifier, "status": "stale_removed"})
                continue
            resolved = group.resolve(strict=True)
            inode = record.get("inode")
            if (
                root not in resolved.parents
                or type(inode) is not int
                or resolved.stat().st_ino != inode
            ):
                raise ValueError("Cgroup identity mismatch")
            if _owner_is_active(record):
                results.append({"id": identifier, "status": "active_owner"})
                continue
            (resolved / "cgroup.kill").write_text("1")
            for _ in range(100):
                if "populated 0" in (resolved / "cgroup.events").read_text():
                    break
                time.sleep(0.02)
            resolved.rmdir()
            marker.unlink(missing_ok=True)
            results.append({"id": identifier, "status": "killed"})
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            results.append({"id": identifier, "status": "invalid"})
    return results
