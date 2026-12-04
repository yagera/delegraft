# Known issues

Personal Developer Preview and v0.1.0 are not ready. Trusted Local is not an OS sandbox: the worker can have the user's filesystem, credential, shell and network authority. Delegraft does not enforce a ban on worker push or merge. The external verifier can be read or changed by the worker; comparing patch digests before and after verification does not protect the verifier or eliminate races. Secret-pattern detection blocks a few obvious diff patterns but is not complete DLP; raw Store APIs are not redacted.

CLI JSONL approval requests are not forwarded, and `waiting_for_approval` is not implemented for that transport. stdin is closed, so interactive approvals may time out. OpenCode's documented ACP and experimental server API expose permission requests and replies, but Delegraft has not implemented either transport. Process-group cancellation has a regression test for an ordinary child but cannot guarantee containment of detached processes or crashes. Recovery does not automatically replay work and requires all processes to respect the ownership lock.

Explicit apply/rollback are experimental. They reject known dirty, untracked, ignored, conflicting, symlinked or changed inputs and require a patch digest confirmation, but cannot eliminate concurrent filesystem or worker races. Existing accepted tasks without a verification-bound digest cannot be applied through the CLI. No user project has been modified in the application tests.

Usage observations are incomplete: CLI streams can omit steps, event IDs and counter semantics vary, and reported step sums are not authoritative totals. Historic tasks lack per-step observations. Subscription usage, full cost, reliable total token usage and complete tool counts are unknown. No savings claim is justified.

Global Codex connect/disconnect and CLI task cancel are not implemented. Cancellation is available through the owning MCP server. Clean-only worktree removal is available but can refuse legitimate worktrees with ignored files. Native and Sandboxed profiles remain unimplemented; do not infer isolation from Trusted Local.
