# Acceptance criteria

Release requires clean installation, diagnostics, MCP protocol and Codex discovery, actual Codex delegation to OpenCode in an isolated synthetic repository, independent tests and diff review, a confirmed repair cycle, timeout and cancellation, persisted recovery, adapter extensibility, security checks and passing automated tests. None of the live bridge criteria are yet verified.

Security hardening and an independent security audit are mandatory for a stable public release. The requirements are enumerated in THREAT_MODEL.md. Regular dogfooding additionally requires mitigation of critical verifier, subprocess and secret-handling risks. A limited synthetic E2E does not satisfy those conditions. Third-party optimizers require explicit trust and data-access boundaries before integration.

Personal Developer Preview has separate criteria in PERSONAL_PREVIEW.md. A completed synthetic E2E or repair does not by itself satisfy verifier protection, process containment or secret-handling requirements.
