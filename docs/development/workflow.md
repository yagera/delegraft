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
