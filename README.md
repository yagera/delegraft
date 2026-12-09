# Delegraft

Delegate intelligently. Optimize continuously.

Delegraft is an early-stage, agent-agnostic orchestration and performance-engineering project. It is **not** a released secure sandbox or production bridge. The current implementation is a Personal Developer Preview hardening candidate with explicit Observe, Trusted Local, Native, Experimental and Sandboxed profile contracts.

The source repository is never modified until an explicitly confirmed, verified patch is applied. A Git worktree is not a security sandbox, and a worker may have the user's host authority in Trusted Local mode.

## Current capabilities

- MCP stdio bridge with task submission, status, bounded diff, verification, review, repair, cancellation and cleanup.
- OpenCode CLI JSONL transport with bounded events, timeout/cancellation and optional owned-cgroup containment.
- SQLite task/event persistence with private state-directory checks, compare-and-swap transitions and no automatic replay.
- Isolated black-box verification with read-only workspace, no network and a trusted controller.
- Explicit patch preview, digest-confirmed apply and conservative rollback.
- Opt-in, preview-first Codex TOML connection.
- Deterministic Preview E2E scenario using a synthetic executable.

## Not implemented or not verified

- Authenticated OpenCode filesystem/network isolation and an enforced provider egress policy.
- Production ACP approval/cancellation with a trusted human channel.
- Full secret DLP, protected command-mode verification, legacy database scrubbing and independent security audit.
- TUI, Delegraft Studio, external API gateway and optimizer integrations.

See [project status](docs/PROJECT_STATUS.md), [handover](docs/development/handover.md), [architecture](docs/ARCHITECTURE.md), [Preview criteria](docs/PERSONAL_PREVIEW.md) and [known issues](docs/KNOWN_ISSUES.md).

## Development

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/ruff check src tests
.venv/bin/delegraft doctor --json
```

Do not run live or paid model calls without explicit consent. Observe is the default.

## Platforms

Linux x86_64/ARM64, macOS Apple Silicon/Intel, Windows x86_64 and architectural
Windows ARM64 compatibility are target requirements. Basic CLI, MCP, state,
SQLite, Git and fake-adapter workflows must not require Docker, WSL2, Linux or
administrator privileges. Protected execution is capability-gated: Linux has
bubblewrap/cgroup backends; macOS and Windows protected backends are planned and
currently fail closed. See `docs/COMPATIBILITY.md` and
`docs/development/platform-audit.md`.

Platform diagnostics:

```sh
delegraft doctor --platform
delegraft doctor --capabilities
delegraft doctor --json
```

Optional execution backends are detected, not assumed. Protected modes fail
closed when the required capability is unavailable.
