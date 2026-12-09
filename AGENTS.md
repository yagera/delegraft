# Agent instructions

This repository is an experimental, security-sensitive agent orchestration project. Read `docs/development/handover.md` first, then the current-state section of `docs/PROJECT_STATUS.md`, followed by the architecture and decision documents relevant to the subsystem you will change. Keep code, tests, documentation and public interfaces in English. Never read credentials, never change global user configuration, and never treat a Git worktree as a security sandbox. Model claims are not verification.

## Roles

- OpenCode is the primary implementation engineer: implementation of agreed designs, tests, bug fixes, refactoring, documentation and CI/CD.
- Codex is the independent reviewer and architect for security-sensitive or cross-cutting changes, and decides readiness for merge. Do not invoke Codex for routine implementation work.
- ChatGPT/product planning develops product direction, requirements and prioritisation. It does not grant security exceptions.
- The user grants consent for live model calls, provider authorisation, security-policy changes and any action that can affect user data.

No agent may silently change a trust boundary, weaken a security requirement, or convert an experimental profile into a production one without explicit user consent and independent review.

## Read order and sources of truth

1. `docs/development/handover.md` — operating contract, module map, current priorities.
2. `docs/PROJECT_STATUS.md` — the `## Current state` section is current; the historical log is not.
3. `docs/ARCHITECTURE.md` and `docs/adr/` — boundaries and accepted decisions.
4. `docs/THREAT_MODEL.md` and `docs/ACCEPTANCE_CRITERIA.md` — security and release gates.
5. `docs/PERSONAL_PREVIEW.md` — the current milestone criteria.
6. `docs/IMPLEMENTATION_PLAN.md` and `docs/ROADMAP.md` — sequencing and long-term direction.
7. `docs/KNOWN_ISSUES.md` and `docs/development/workflow.md` — limitations and commands.

When documentation conflicts, prefer observed code and test results, then update the documentation. Do not present planned functionality as implemented.

## Cross-platform requirement

Linux x86_64/ARM64, macOS Apple Silicon/Intel and Windows x86_64 are target
platforms. Windows ARM64 must remain architecturally compatible and its
dependencies must be checked. A user must not need Linux, Docker or WSL2 for
basic Delegraft operation. Linux-specific mechanisms belong behind platform
contracts; protected profiles fail closed when the required capability is absent.
Do not add scattered OS checks or duplicate the domain core per platform.

The platform map and current matrix are in
`docs/development/platform-audit.md` and `docs/COMPATIBILITY.md`.

## Repository map

- `src/delegraft/platform/` — contracts, capability detection, paths, file locks, process control, filesystem security and backend factory.
- `src/delegraft/core.py` — domain state machine, events, adapter contracts.
- `src/delegraft/manager.py` — task lifecycle, execution policy, verification, review, repair.
- `src/delegraft/storage.py` — SQLite task/event persistence and recovery.
- `src/delegraft/state.py` — private state-directory and state-file hardening.
- `src/delegraft/workspace.py` — detached Git worktrees, diffs and cleanup.
- `src/delegraft/verification.py` — trusted commands and isolated black-box verification.
- `src/delegraft/isolation.py`, `cgroups.py`, `_cgroup_exec.py` — Linux offline isolation and cgroup leases.
- `src/delegraft/adapters/opencode.py` — OpenCode CLI JSONL transport and containment.
- `src/delegraft/adapters/acp.py` — experimental ACP transport.
- `src/delegraft/mcp_server.py` — MCP stdio interface.
- `src/delegraft/cli.py` — user-facing CLI and MCP launcher.
- `src/delegraft/apply.py` — verified patch apply and rollback.
- `src/delegraft/control.py` — private cancellation socket.
- `src/delegraft/codex_connection.py` — opt-in Codex TOML connection.
- `src/delegraft/usage.py` — bounded usage observations.
- `tests/` — deterministic unit, integration and real-process tests.

## Current stage

The project is in Personal Developer Preview hardening. The live execution baseline is experimental and Observe is the default. Trusted Local is an explicitly opted-in mode, not an OS sandbox. Protected profiles fail closed. Do not start UI, gateway, optimizer or broad roadmap implementation before the Preview P0 gates are closed. The ordered P0 list is in `docs/development/handover.md`.

## Commands

From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src/delegraft/security.py src/delegraft/storage.py src/delegraft/usage.py src/delegraft/state.py src/delegraft/cgroups.py src/delegraft/platform src/delegraft/egress.py src/delegraft/egress_bridge.py src/delegraft/sandbox_launcher.py src/delegraft/adapters/protected_opencode.py tests/test_egress.py tests/test_security.py tests/test_storage.py tests/test_usage.py tests/test_state.py tests/test_cgroups.py tests/test_e2e_preview.py tests/test_platform.py tests/test_services.py
.venv/bin/mypy --check-untyped-defs --follow-imports=silent --ignore-missing-imports src/delegraft/security.py src/delegraft/storage.py src/delegraft/state.py src/delegraft/profiles.py src/delegraft/platform src/delegraft/egress.py src/delegraft/adapters/protected_opencode.py
.venv/bin/delegraft doctor --json
```

Expand format and type coverage incrementally; do not perform a repository-wide cosmetic reformat that obscures a security or Preview change. All required checks must be green before a commit is pushed.

## Definition of Done

A change is done only when:

- the behaviour is implemented and covered by an appropriate test type;
- the full test suite passes, and new regression/adversarial tests are present where relevant;
- `ruff check` passes; formatting and type checks are expanded or kept green;
- documentation and the current-state section reflect actual results;
- no secrets, credentials, personal absolute paths or private state enter Git;
- no security requirement, profile gate or trust boundary is weakened;
- the change has an atomic English Conventional Commit and is pushed only to the current feature branch.

Distinguish mock tests, deterministic integration tests, real-process tests, real model execution and protected live E2E. Never describe one as another.

## Git workflow

Use the existing Git identity. Make small, logically complete Conventional Commits in English. Do not add AI-generated attribution, `Assisted-by`, or `Co-authored-by` trailers. Preserve third-party authorship and licence notices.

Before committing, inspect `git status`, the diff and staged files. Stage only task-related changes. Before pushing, run the relevant tests, linters and type checks and inspect the remote branch. Push only to the current feature branch. Never:

- merge into `main`;
- force push, hard reset, rewrite published history or run destructive cleanup;
- delete user changes, branches or worktrees without permission;
- change repository visibility, publish packages, create releases or stable tags;
- change global user configuration;
- run paid or live model calls without explicit consent.

Keep Draft PR #1 as the integration PR; do not create a duplicate.

## Security rules

- Observe is the default. Protected profiles fail closed.
- Trusted Local requires explicit consent and disclosure that the worker has the user's host authority.
- Worktrees are not sandboxes. Do not claim filesystem, network or credential isolation unless it is enforced outside the worker and verified by tests.
- Never read credentials, provider databases, SSH keys, shell history or private configuration. Never request secrets in chat.
- Do not mount or copy the user's complete OpenCode database. A worker-readable credential is not secret from that worker.
- Do not treat `HTTP_PROXY`, environment variables or client permission decisions as proof of network or tool enforcement.
- Do not use global process-killing commands. Recover only strictly identified, owned cgroup leases.
- Known-pattern secret checks are not a complete DLP solution. Document the real guarantees and limits.
- Do not migrate, scrub or delete existing user databases without explicit consent.
- New third-party optimizers require documented trust and data-access boundaries before integration.

## Live-run protocol

Before any live model call, stop and obtain explicit user consent. State:

- model identifier and whether it is free or paid;
- number and purpose of calls;
- exact commands and identity/XDG directories used;
- files and network endpoints the worker can reach;
- expected result and verification method;
- residual risks and evidence that will be retained.

Use a synthetic repository, never user data. Do not fall back to a paid model automatically. Do not run live model calls as part of the ordinary test suite.

## Stop conditions

Stop and ask the user only when:

- authorisation or a live-run consent is required;
- an agreed architecture or security policy must change;
- user data could be lost or exposed;
- a required isolation or network guarantee cannot be implemented safely within the current boundary;
- the context or work limit is exhausted.

In the last case, leave the tree clean and reproducible and update `docs/development/handover.md` and `docs/PROJECT_STATUS.md`.
