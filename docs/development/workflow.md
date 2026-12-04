# Local workflow

Delegraft is experimental. Observe is the default. Trusted Local uses the agent's existing authority and is not a sandbox; obtain explicit consent for each agreed use. Do not use it for regular dogfooding before the security criteria are met.

From the repository, install and diagnose:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/delegraft doctor --json
```

A temporary Codex connection can be supplied as CLI overrides, without registering a global server. Run this from the Delegraft checkout:

```sh
codex -a on-request -s read-only \
  -c "mcp_servers.delegraft.command=\"$(pwd)/.venv/bin/delegraft\"" \
  -c 'mcp_servers.delegraft.args=["mcp","serve"]'
```

The command starts Observe. Stopping that Codex session disconnects this temporary configuration; no global disconnect operation is needed. The MCP server itself can be started as `.venv/bin/delegraft mcp serve` over stdio. For Trusted Local, supply `--trusted-local --project PROJECT --worktrees WORKTREES --verifier VERIFIER` to the server command, with the worktree root and trusted verifier outside PROJECT. The verifier is a Python file and is not protected from the worker. Use an isolated state directory via the MCP server's `DELEGRAFT_STATE_DIR` environment setting; Codex may not forward shell environment variables. Multiple servers cannot own the same state directory. No global connect/disconnect CLI commands are implemented.

Within Codex, delegate through `delegate_task`, poll `get_task_status`, obtain `get_task_diff`, run the configured `verify_task`, inspect the result and use `review_task` to accept, reject or request changes. `continue_task` resumes a recorded worker session with feedback; repair is limited to three rounds. `cancel_task` cancels a running task; `cleanup_task` refuses dirty or unregistered worktrees. `get_task_result` exposes available usage observations. Dedicated task-list and metrics CLI commands are not implemented. Client approval forwarding and detached process containment are not guaranteed.

For an offline state directory, `.venv/bin/delegraft agents list --json`, `delegraft task list --state-dir STATE`, `delegraft task status TASK --state-dir STATE`, `delegraft task diff TASK --state-dir STATE`, and `delegraft metrics TASK --state-dir STATE` provide read-only views. The state database may be read while its server owns the lock. After the server stops, `delegraft task apply TASK --state-dir STATE --project PROJECT` previews an accepted patch and prints its SHA-256. Only after explicit user approval, repeat with `--confirm SHA256` to apply; `--reverse --confirm SHA256` attempts rollback only if the project contains exactly the accepted change. The implementation is conservative and rejects dirty, untracked or ignored files, wrong base, changed patch, and unsafe symlinks. It is not protected against all concurrent filesystem races. Legacy accepted tasks without an integrity record cannot be applied through this command. Cancellation is available through MCP while its owning server is running; task cancel and global connect/disconnect CLI commands are not implemented.

A small known-pattern secret check can withhold a diff; it does not detect every secret. Review the displayed patch before copying its digest into `--confirm`. Apply/rollback need exclusive ownership of the state directory, so stop the owning MCP server first. `--reverse` only works when current project changes exactly match the accepted patch and no extra ignored files are present. Neither action performs push or merge. Patch and verifier integrity checks do not protect against a malicious Trusted Local worker or concurrent filesystem changes.
