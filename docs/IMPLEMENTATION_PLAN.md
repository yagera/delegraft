# Implementation plan

1. Establish domain contracts, dependency and security decisions, and reproducible development setup.
2. Implement bounded JSONL parsing and OpenCode subprocess lifecycle; preserve raw usage and do not assume cache token semantics.
3. Add SQLite persistence and recovery without automatic replay, isolated worktrees, policies, and independent verification.
4. Add asynchronous MCP operations, review and bounded repair, then test Codex-to-OpenCode end to end in a synthetic repository. Do not dogfood before security and bridge acceptance.

## Mandatory security hardening

Before regular dogfooding, protect verifier artifacts from workers, contain child processes during cancellation and crashes, and prevent secrets from entering persisted data. Before a stable public release, implement and independently audit filesystem and process isolation, HOME and credential protection, least privilege, controlled network access, enforceable shell/tool/external-directory restrictions and Git push/merge policy, protected configuration, prompt-injection defenses, scoped provider authentication, secret filtering for logs, telemetry, memory and caches, action audit, negative security tests, third-party integration trust boundaries, dependency and supply-chain security. Protected profiles must fail closed; Trusted Local requires explicit consent and clear disclosure. Define data access boundaries before adding third-party optimizers. A limited synthetic E2E is not approval for regular dogfooding.
