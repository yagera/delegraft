# Implementation plan

1. Establish domain contracts, dependency and security decisions, and reproducible development setup.
2. Implement bounded JSONL parsing and OpenCode subprocess lifecycle; preserve raw usage and do not assume cache token semantics.
3. Add SQLite persistence and recovery without automatic replay, isolated worktrees, policies, and independent verification.
4. Add asynchronous MCP operations, review and bounded repair, then test Codex-to-OpenCode end to end in a synthetic repository. Do not dogfood before security and bridge acceptance.

## Mandatory security hardening

Before regular dogfooding, protect verifier artifacts from workers, contain child processes during cancellation and crashes, and prevent secrets from entering persisted data. Before a stable public release, implement and independently audit filesystem and process isolation, HOME and credential protection, least privilege, controlled network access, enforceable shell/tool/external-directory restrictions and Git push/merge policy, protected configuration, prompt-injection defenses, scoped provider authentication, secret filtering for logs, telemetry, memory and caches, action audit, negative security tests, third-party integration trust boundaries, dependency and supply-chain security. Protected profiles must fail closed; Trusted Local requires explicit consent and clear disclosure. Define data access boundaries before adding third-party optimizers. A limited synthetic E2E is not approval for regular dogfooding.

After Personal Developer Preview, design a shared task API and event subscription used by CLI, MCP, a Textual TUI and a local FastAPI/React/TypeScript/Tailwind/shadcn/ECharts web dashboard. Dashboard access must be local by default, authenticated and protected from CSRF and unauthorized requests. Do not duplicate backend state or bypass policies, approvals or budgets. Add a client/model/provider registry with capability discovery, independent roles and explicit budgets; discover actual model identifiers and never automatically fall back to paid models without consent and budget. Do not implement large UI surfaces or optimizer integrations before Preview security gates.
