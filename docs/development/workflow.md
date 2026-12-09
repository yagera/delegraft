# Local workflow

Delegraft is experimental. Observe is the default. Trusted Local uses the agent's existing authority and is not a sandbox; obtain explicit consent for each agreed use. Do not use it for regular dogfooding before the security criteria are met.

From the repository, install and diagnose:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/delegraft doctor --json
```

A temporary Codex connection can be supplied as CLI overrides, without registering a global server. Run this from the Delegraft checkout:

```sh
codex -a on-request -s read-only \
  -c "mcp_servers.delegraft.command=\"$(pwd)/.venv/bin/delegraft\"" \
  -c 'mcp_servers.delegraft.args=["mcp","serve"]'
```

The command starts Observe. Stopping that Codex session disconnects this temporary configuration; no global disconnect operation is needed. The MCP server itself can be started as `.venv/bin/delegraft mcp serve` over stdio. For Trusted Local, supply `--trusted-local --project PROJECT --worktrees WORKTREES` and either `--verifier VERIFIER` (command mode) or `--verification-mode blackbox --blackbox-program PROGRAM --blackbox-cases CASES.json`. The worktree root, verifier and cases file are outside PROJECT. Trusted Local worker execution is placed in an owned cgroup; this is containment, not a full sandbox. Use an isolated state directory via the MCP server's `DELEGRAFT_STATE_DIR` environment setting; Codex may not forward shell environment variables. Multiple servers cannot own the same state directory.

Black-box verification is the supported protected controller path: the program runs with a read-only workspace and no network, and the trusted controller compares bounded stdout and exit status. It is limited to selected deterministic cases; it is not an arbitrary Python test suite. If bubblewrap or cgroup isolation is unavailable, verification fails closed.

```sh
.venv/bin/delegraft mcp serve --trusted-local --project /path/to/repo \
  --worktrees /path/outside/repo --verification-mode blackbox \
  --blackbox-program main.py --blackbox-cases /path/outside/repo/cases.json
```

Optional configuration:

```toml
[agent]
model = "opencode/deepseek-v4.1-flash-free"
timeout_seconds = 300
max_repair_rounds = 3
```

Pass it with `--config /path/to/agent.toml`. CLI flags override config values. The state directory must be owned by the current user and mode `0700`; SQLite, WAL, SHM and lock files are private. Existing public state directories fail closed rather than being silently migrated.

Within Codex, delegate through `delegate_task`, poll `get_task_status`, obtain `get_task_diff`, run the configured `verify_task`, inspect the result and use `review_task` to accept, reject or request changes. `continue_task` resumes a recorded worker session with feedback; repair is limited by configuration. `cancel_task` cancels a running task; `cleanup_task` refuses dirty or unregistered worktrees. `get_task_result` exposes last-step and aggregate usage observations; unknown fields are not reported as zero. Client approval forwarding and detached-process containment outside the owned cgroup are not guaranteed.

For an offline state directory, `.venv/bin/delegraft agents list --json`, `delegraft task list --state-dir STATE`, `delegraft task status TASK --state-dir STATE`, `delegraft task diff TASK --state-dir STATE`, and `delegraft metrics TASK --state-dir STATE` provide read-only views. The state database may be read while its server owns the lock. After the server stops, `delegraft task apply TASK --state-dir STATE --project PROJECT` previews an accepted patch and prints its SHA-256. Only after explicit user approval, repeat with `--confirm SHA256` to apply; `--reverse --confirm SHA256` attempts rollback only if the project contains exactly the accepted change. The implementation is conservative and rejects dirty, untracked or ignored files, wrong base, changed patch, and unsafe symlinks. It is not protected against all concurrent filesystem races. Legacy accepted tasks without an integrity record cannot be applied through this command. Cancellation is available through MCP or the CLI while the owning server is running.

A small known-pattern secret check can withhold a diff; it does not detect every secret. Review the displayed patch before copying its digest into `--confirm`. Apply/rollback need exclusive ownership of the state directory, so stop the owning MCP server first. `--reverse` only works when current project changes exactly match the accepted patch and no extra ignored files are present. Neither action performs push or merge. Patch and verifier integrity checks do not protect against a malicious Trusted Local worker or concurrent filesystem changes.

To preview a persistent Observe-only Codex connection to an explicitly selected TOML file, first create a private state directory, then run:

```sh
mkdir -m 700 -p /absolute/path/to/private-state
.venv/bin/delegraft connect codex --config /absolute/path/to/config.toml --state-dir /absolute/path/to/private-state --executable "$(pwd)/.venv/bin/delegraft"
```

Only after separately approving the displayed change, repeat with `--confirm`. Existing configuration is backed up privately; an unmanaged `delegraft` server or a modified managed block is not overwritten. Preview disconnection with `.venv/bin/delegraft disconnect codex --config /absolute/path/to/config.toml`; add `--confirm` only after approval. No global configuration is changed automatically. Configuration editing cannot eliminate races with unrelated non-cooperating writers.

While the owning MCP server is running, `.venv/bin/delegraft task cancel TASK_ID --state-dir STATE` requests cancellation over a private Unix socket. It does not claim containment of independently detached processes, although a contained worker is killed through its owned cgroup.

When a task reports `failure_kind: rate_limited`, a recorded worker session may be explicitly resumed once through MCP `retry_rate_limited_task` with an instruction; the existing model is retained. There is no automatic paid fallback and no guarantee of immediate quota recovery.

For a deterministic end-to-end check that does not call a model:

```sh
.venv/bin/python scripts/e2e_preview.py
```

Live mode requires explicit consent and `--confirm-live`; see `docs/development/e2e-preview.md`. Do not run live or paid calls without approval.

## Experimental protected egress path

The protected path is explicit and currently Linux/bubblewrap-only. It does not require or imply Trusted Local. It requires
a private separate identity, a host-pinned destination allowlist and black-box
verification. It is not selected by default and must not be used with a live
provider until the separate identity is authenticated and the user consents.

```sh
.venv/bin/delegraft mcp serve --protected-egress \
  --project /path/to/project --worktrees /path/outside/project \
  --identity "$HOME/.local/share/delegraft-identity" \
  --allow EXACT_PROVIDER_HOST:443 \
  --verification-mode blackbox --blackbox-program main.py \
  --blackbox-cases /path/outside/worktrees/cases.json
```

The broker pins the allowlisted destination, the worker runs in a network
namespace with no host route and reaches a Unix-socket broker through a
sandbox-loopback bridge. IP literals, localhost, IPv6, unlisted hosts and
arbitrary CONNECT are denied. HTTPS CONNECT is opaque; the allowlist controls
the destination, not encrypted content. The separate identity is not yet
authenticated by the project; obtain user consent and use the documented
`opencode auth login` command with private XDG roots.
