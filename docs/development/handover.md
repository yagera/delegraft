# Development handover

This document is the operating contract for a new implementation agent. It complements `AGENTS.md`; the latter contains mandatory rules. The current state lives in the `## Current state` section of `docs/PROJECT_STATUS.md`. Historical paragraphs in that file are not a current specification.

## Mission

Delegraft is an agent-agnostic delegation and performance-engineering platform. The immediate milestone is Personal Developer Preview, not a broad UI or optimizer release. The Preview must demonstrate safe, bounded, independently verified work on a synthetic repository.

The long-term direction — Universal Agent Bridge, context intelligence, optimizer ecosystem, adaptive intelligence, TUI/Studio and the external API gateway — is recorded in `docs/ROADMAP.md`. Do not implement those surfaces before Preview security gates are satisfied.

## Role split

| Role | Responsibility |
| --- | --- |
| OpenCode | Primary implementation, tests, bug fixes, refactoring, documentation, CI/CD. |
| Codex | Architecture, independent review, security audit, critical-change verification, merge decision. Not invoked for routine implementation. |
| ChatGPT/product | Concept, requirements, prioritisation, report analysis. |
| User | Consent for live runs, provider identity, security-policy changes and any action affecting user data. |

An implementation agent may challenge a design, but must not silently change a trust boundary or weaken an agreed criterion.

## Architecture map

```
CLI / MCP
   |
TaskManager (policy, lifecycle, review, repair)
   |        |            |
Store    Workspace    Adapter (OpenCode CLI JSONL / ACP)
   |        |            |
SQLite   Git worktree  subprocess / cgroup / isolation
   |
Verification (trusted command or isolated black-box controller)
   |
Apply / rollback
```

Key invariants:

- `State` transitions are validated by `core.transition`; compare-and-swap prevents concurrent state loss.
- A worker claim is never verification. Acceptance requires a successful independent verification result bound to the accepted patch digest.
- The source repository is not modified until an explicit, digest-confirmed apply.
- Recovery never automatically replays an interrupted task.
- Observe is the default; Trusted Local requires explicit consent; protected profiles fail closed.
- The verification controller, not the child, decides pass/fail.

Module responsibilities are listed in `AGENTS.md`.

## Current implementation state

- Baseline before this handover update: 75 tests. The current suite has 112 tests; the hosted CI runner reports fewer tests because it lacks the local cgroup/bubblewrap capabilities; the cross-platform matrix passes on Ubuntu, macOS Apple Silicon/Intel and Windows x86_64. Use the latest `## Current state` and actual local output.
- State directory and SQLite/WAL/SHM/lock hardening is implemented in `state.py`.
- Black-box verification can be selected through CLI/MCP and is bound to the patch digest.
- Worker processes can be placed in an owned cgroup lease; stale leases are recovered at manager startup with strict identity checks.
- `AgentConfig` and `ExecutionProfile` are integrated into the MCP launcher and TaskManager policy checks.
- ACP remains experimental and is not selected by the production launcher.
- Trusted Local is still **not** an OS sandbox. Authenticated OpenCode filesystem/network isolation is not complete.
- Protected provider access and enforced egress remain blocked on a separately authorised identity and an externally enforced network policy.

## Current P0 order

1. **P0.1 State security** — done for the main state path; continue reviewing prompts, approvals, verifier output, patches, MCP responses and legacy databases.
2. **P0.2 Protected verification** — black-box controller integrated; command-mode verification remains trusted-local only.
3. **P0.3 Containment and crash recovery** — cgroup worker containment and stale-lease recovery implemented; full protected worker path still depends on P0.5.
4. **P0.4 Configuration and profiles** — integrated; expand integration tests as needed.
5. **P0.5 Authorised isolated OpenCode** — deterministic broker/bubblewrap/OpenCode mock PoC implemented; still requires a user-authenticated separate identity and a real-provider protected live test. Do not claim completion without that evidence.
6. **P0.6 Approval policy and ACP** — proposal only; production ACP must remain disabled until real properties are verified.
7. **P0.7 Telemetry** — last-step and aggregate observations are separated; completeness remains explicitly unknown.
8. **P0.8 Reproducible E2E** — deterministic scenario and live consent protocol; live execution requires user approval.

## Testing taxonomy

- **Mock tests**: fake adapters or peers, such as `tests/test_mcp.py` and `tests/test_acp.py`.
- **Deterministic integration tests**: real SQLite, Git, subprocesses and MCP stdio with synthetic work.
- **Real-process tests**: real bubblewrap/cgroup and real subprocess lifecycle tests in `tests/test_isolation.py`, `tests/test_cgroups.py`, `tests/test_opencode.py`.
- **Real model execution**: not part of the default suite; requires explicit consent.
- **Protected live E2E**: not yet available; must use the consent protocol and evidence pack.

Never report a mock test as a real containment test.

## Live-run consent protocol

Before a live run, present the exact model, number of calls, commands, identity, files, network policy, expected result and residual risks. Use the free model only if its registry entry is confirmed. Never automatically fall back to a paid model. Keep an evidence pack with versions, commands, results and sanitised logs; no credentials or raw provider messages.

## Git and review workflow

- Work on the current feature branch and push there; do not merge to `main`.
- Use atomic English Conventional Commits without AI attribution.
- Run full tests before each commit; run lint/type checks and inspect the diff.
- Keep Draft PR #1 as the integration PR.
- Request Codex review only for security-sensitive, architectural or release decisions; do not spend Codex limits on routine implementation.
- Update `docs/PROJECT_STATUS.md` with actual test counts and known failures.

## Handover checklist for the next agent

1. Read `AGENTS.md`, this file and the current-state section of the status document.
2. Run the full suite and confirm the baseline.
3. Inspect `git status` and the PR state.
4. Pick the first incomplete P0 item; do not start UI/gateway/optimizer work.
5. For P0.5, stop and request the user’s identity authorisation and the network-policy decision before any live provider call.
6. Leave the tree clean, tests green and this document updated if the stage changes.

## Cross-platform handover

The platform abstraction layer is under `src/delegraft/platform/`. The core must
not import `fcntl`, POSIX signals, `/proc`, `/sys` or Unix sockets directly;
those mechanisms belong behind contracts selected by capability detection.
Windows uses the file-lock and filesystem-ACL backends; Unix-socket cancellation
and cgroup/bubblewrap execution are Linux/macOS or Linux-only and must be
capability-gated. Do not claim macOS or Windows protected execution until the
compatibility matrix contains verified negative tests.

Current target platforms: Linux x86_64/ARM64, macOS Apple Silicon/Intel, Windows
x86_64 and architectural Windows ARM64. A Linux-only Preview may finish first,
but is not a cross-platform release.
