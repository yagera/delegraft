# Implementation plan

1. Establish domain contracts, dependency and security decisions, and reproducible development setup.
2. Implement bounded JSONL parsing and OpenCode subprocess lifecycle; preserve raw usage and do not assume cache token semantics.
3. Add SQLite persistence and recovery without automatic replay, isolated worktrees, policies, and independent verification.
4. Add asynchronous MCP operations, review and bounded repair, then test Codex-to-OpenCode end to end in a synthetic repository. Do not dogfood before security and bridge acceptance.

## Current Personal Developer Preview sequence

1. **State security** — private state directory before SQLite; private database/WAL/SHM/lock files; minimal persisted events; review all output paths. Implemented for the main path; continue adversarial review.
2. **Protected verification** — trusted controller separated from the tested program; read-only workspace, no network, bounded output, digest-bound result; black-box mode integrated into TaskManager/MCP; command mode remains Trusted Local only.
3. **Containment and crash recovery** — owned cgroup before worker execution; stop descendants on timeout/cancel; stale-lease recovery without global process killing; no automatic replay.
4. **Configuration and profiles** — AgentConfig and ExecutionProfile integrated into CLI/MCP/TaskManager; Observe default; Trusted Local explicit; Native/Experimental/Sandboxed fail closed.
5. **Authorized isolated OpenCode** — separate identity and XDG directories; no user HOME/SSH/Codex/OpenCode database/Docker socket/other projects/verifier/state; externally enforced egress. Blocked on user authorization and a network-enforcement decision.
6. **Approval policy and ACP** — keep ACP experimental; no MCP-tool approval as human consent; evaluate a pre-declared Restricted Preview only after an external policy boundary exists.
7. **Telemetry** — separate last-step and aggregate usage; unknown values remain unknown; no unverified cost or subscription claims.
8. **Reproducible E2E** — deterministic synthetic scenario plus a separately consented live scenario; evidence pack without secrets.

## Mandatory security hardening

Before regular dogfooding, protect verifier artifacts from workers, contain child processes during cancellation and crashes, and prevent secrets from entering persisted data. Before a stable public release, implement and independently audit filesystem and process isolation, HOME and credential protection, least privilege, controlled network access, enforceable shell/tool/external-directory restrictions and Git push/merge policy, protected configuration, prompt-injection defenses, scoped provider authentication, secret filtering for logs, telemetry, memory and caches, action audit, negative security tests, third-party integration trust boundaries, dependency and supply-chain security. Protected profiles must fail closed; Trusted Local requires explicit consent and clear disclosure. Define data access boundaries before adding third-party optimizers. A limited synthetic E2E is not approval for regular dogfooding.

After Personal Developer Preview, design a shared task API and event subscription used by CLI, MCP, a Textual TUI and a local FastAPI/React/TypeScript/Tailwind/shadcn/ECharts web dashboard. Dashboard access must be local by default, authenticated and protected from CSRF and unauthorized requests. Do not duplicate backend state or bypass policies, approvals or budgets. Add a client/model/provider registry with capability discovery, independent roles and explicit budgets; discover actual model identifiers and never automatically fall back to paid models without consent and budget. Do not implement large UI surfaces or optimizer integrations before Preview security gates.

After Preview security and bridge requirements, research and version-check a Universal Orchestrator Adapter against official Codex app-server, SDK and CLI interfaces and comparable agent transports. Then design a common streaming task/session API and event source, followed by an interactive Textual TUI and local Delegraft Studio web UI. Prompt Studio, context compilation, memory, benchmarking and adaptive optimization are subsequent dependent work, not implemented UI features. Keep all interfaces on shared state and enforce authorization, CSRF/DNS-rebinding protection, approvals, budgets and execution policies at the shared boundary.

Long-term orchestration, context intelligence, optimizer, adaptive intelligence, UI and external API gateway requirements are recorded in `docs/ROADMAP.md`.

## Cross-platform sequence

Cross-platform core work proceeds alongside Linux Preview hardening:

1. Keep the domain core, SQLite, MCP, Git worktree and fake-adapter paths
   platform-independent; replace POSIX-only imports with platform contracts.
2. Add capability detection and `doctor --platform` / `doctor --capabilities`.
3. Add Linux, macOS and Windows CI core jobs; Linux-specific security tests use
   capability-based skips, not whole-module exclusion.
4. Implement Linux containment/sandbox backends fully; add Windows Job
   Object/AppContainer and macOS process/VM backends only after negative tests.
5. Add Windows ARM64 dependency and wheel checks; macOS Intel/Apple Silicon
   runners.
6. Do not call Preview cross-platform until the compatibility matrix contains
   verified evidence for each platform. A Linux-only Preview may be completed
   first, but must be named Linux-specific.

## Post-Preview product priorities

After Personal Developer Preview, do not wait for v1.0 to test demand. Sequence:
dogfooding Delegraft on itself; simple installation/connection; minimal
Benchmark Engine; first measurable context optimizations; basic TUI; Web Studio
and Mission Control; first external users; ecosystem expansion driven by
measurements and feedback.

The primary metric is cost per successfully completed, independently verified
task, including all attempts, review, repair, verification and optimization.
Track success rate, observed tokens, cache usage, latency, manual interventions,
repair attempts, resource usage and time to verified result. Compare vanilla,
static optimization and adaptive optimization on reproducible tasks. Do not mix
API cost, estimated cost, subscription usage and unknown cost, and never present
demonstration values as benchmark results.
