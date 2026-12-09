# Acceptance criteria

Release requires clean installation, diagnostics, MCP protocol and Codex discovery, actual Codex delegation to OpenCode in an isolated synthetic repository, independent tests and diff review, a confirmed repair cycle, timeout and cancellation, persisted recovery, adapter extensibility, security checks and passing automated tests.

The automated suite is deterministic and does not by itself prove live Codex/OpenCode execution. The hosted CI runner skips real cgroup/bubblewrap tests; those must be run locally or in a dedicated privileged runner. Historical live observations in `docs/PROJECT_STATUS.md` are not a substitute for a reproducible evidence pack. Real model execution and protected live E2E require explicit user consent and must be reported separately from mock, deterministic integration and real-process tests.

## Current verification status

- MCP stdio, task lifecycle, verification, review, repair, apply/rollback, cancellation and state recovery have deterministic and real-process coverage.
- A synthetic Preview scenario exercises the full local lifecycle with a fake executable, not a live model.
- The command-mode verifier is not protected from a Trusted Local worker; protected black-box verification is the supported controller path. One explicitly consented sandboxed live E2E passed verification, acceptance, apply and rollback; it is not a general live-test authorization.
- Authenticated OpenCode isolation, enforced egress, production ACP approval, crash-time cleanup and full secret DLP remain unverified or unimplemented.
- An independent security audit has not been performed.

Security hardening and an independent security audit are mandatory for a stable public release. The requirements are enumerated in THREAT_MODEL.md. Regular dogfooding additionally requires mitigation of critical verifier, subprocess and secret-handling risks. A limited synthetic E2E does not satisfy those conditions. Third-party optimizers require explicit trust and data-access boundaries before integration.

Personal Developer Preview has separate criteria in PERSONAL_PREVIEW.md. A completed synthetic E2E or repair does not by itself satisfy verifier protection, process containment or secret-handling requirements.

## Cross-platform acceptance

Linux, macOS and Windows are target platforms. Basic CLI, MCP, configuration,
SQLite, Git worktree, apply/rollback and fake-adapter lifecycle must be
exercised on all three. Protected execution claims require platform-specific
capability probes and negative tests; a green installation job is not a security
proof. Windows ARM64 must remain dependency-compatible and be checked when a
runner is available. A Linux Personal Preview may be accepted first, but it must
be described as Linux-specific, not cross-platform.
