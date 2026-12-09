"""Portable executable discovery; no hardcoded Linux paths."""

import shutil
from pathlib import Path


class ExecutableDiscovery:
    def find(self, name: str) -> str | None:
        return shutil.which(name)

    def resolve(self, name: str) -> str | None:
        found = self.find(name)
        return str(Path(found).resolve()) if found else None
