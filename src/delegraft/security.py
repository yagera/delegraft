"""Conservative secret-pattern detection; not a complete DLP solution."""

import re


class SensitiveDataError(ValueError):
    """Potential secret found; the value is deliberately not included in the error."""


_PATTERNS = (
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        rb"""(?i)\b(?:api[_-]?key|secret|password|access[_-]?token)\b["']?\s*[:=]\s*["'][^"'\r\n]{8,}["']"""
    ),
)


def require_no_known_secrets(content: bytes) -> None:
    if any(pattern.search(content) for pattern in _PATTERNS):
        raise SensitiveDataError("Potential secret detected in diff; output withheld")
