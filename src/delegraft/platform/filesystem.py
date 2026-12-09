"""Filesystem security backends.

POSIX ownership and mode checks are enforced directly. The Windows backend
applies restrictive ACLs with the system ``icacls`` tool and rejects reparse
points, but is marked partial until verified on Windows runners.
"""

import getpass
import os
import stat
import subprocess
from pathlib import Path

from delegraft.platform.contracts import PlatformSecurityError


class PosixFilesystemSecurity:
    def prepare_directory(self, path: Path, *, create: bool) -> Path:
        if path.is_symlink():
            raise PlatformSecurityError("State directory must not be a symlink")
        if not path.exists():
            if not create:
                raise PlatformSecurityError("State directory does not exist")
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise PlatformSecurityError("State path must be a directory")
        if info.st_uid != os.geteuid():
            raise PlatformSecurityError("State directory must be owned by this user")
        if info.st_mode & 0o077:
            raise PlatformSecurityError(
                "State directory must not be group or world accessible"
            )
        return path

    def check_directory(self, path: Path) -> Path:
        return self.prepare_directory(path, create=False)

    def secure_file(self, path: Path) -> None:
        if path.is_symlink():
            raise PlatformSecurityError("State file must not be a symlink")
        try:
            info = path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISREG(info.st_mode):
            raise PlatformSecurityError("State file must be a regular file")
        if info.st_uid != os.geteuid():
            raise PlatformSecurityError("State file must be owned by this user")
        os.chmod(path, 0o600, follow_symlinks=False)

    def private_regular_file(self, path: Path) -> bool:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return False
        return stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()


class WindowsFilesystemSecurity:
    def _reject_reparse(self, path: Path) -> None:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return
        attributes = getattr(info, "st_file_attributes", 0)
        if attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            raise PlatformSecurityError(
                "Windows reparse points are not supported for state paths"
            )

    def _restrict(self, path: Path, *, directory: bool) -> None:
        user = os.environ.get("USERNAME") or getpass.getuser()
        suffix = ":(OI)(CI)F" if directory else ":F"
        try:
            result = subprocess.run(
                ["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}{suffix}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise PlatformSecurityError("Cannot apply Windows ACL") from exc
        if result.returncode != 0:
            raise PlatformSecurityError("icacls failed to apply a private ACL")

    def prepare_directory(self, path: Path, *, create: bool) -> Path:
        self._reject_reparse(path)
        if not path.exists():
            if not create:
                raise PlatformSecurityError("State directory does not exist")
            path.mkdir(parents=True, exist_ok=True)
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise PlatformSecurityError("State path must be a directory")
        self._restrict(path, directory=True)
        return path

    def check_directory(self, path: Path) -> Path:
        self._reject_reparse(path)
        if not path.exists() or not path.is_dir():
            raise PlatformSecurityError("State path must be a directory")
        return path

    def secure_file(self, path: Path) -> None:
        self._reject_reparse(path)
        if not path.exists():
            return
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise PlatformSecurityError("State file must be a regular file")
        self._restrict(path, directory=False)

    def private_regular_file(self, path: Path) -> bool:
        # The current icacls setup does not remove all pre-existing explicit
        # ACEs. Do not present a file-mode check as ACL privacy; protected
        # paths must fail closed until a Windows ACL verifier is implemented.
        self._reject_reparse(path)
        raise PlatformSecurityError("Windows ACL privacy is not verified")
