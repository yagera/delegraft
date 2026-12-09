# ADR-003: Native execution profile

Status: accepted as a design; implementation is not enabled.

Observe remains the default and prohibits execution. Native is an explicit, per-policy choice that uses an agent client's own authentication and permissions, preserving approvals. It requires user consent, an allowed project, an isolated worktree, bounded execution, ownership and independent verification. Native is not an OS sandbox, and worktrees do not protect the home directory, network or credentials. Client policy and its ability to deny external access and push/merge must be verified before enabling it. An agent's shell may have broader authority than its permission rules imply. An approval request must be surfaced, not silently granted or skipped. The shared OpenCode background service has separate lifecycle concerns; termination must be verified.

Sandboxed remains a distinct profile that adds enforceable OS isolation and fails closed if guarantees are unavailable. Native must not be used to circumvent system controls. Neither native nor sandboxed execution is currently exposed through MCP. The initial gate is a contract, not evidence that the client's policies are enforced.

## Trusted Local (separate profile)

Trusted Local is an explicit user opt-in for an existing locally authenticated agent, scoped to one configured repository and a detached worktree. It retains the client's permissions and approvals and does not disable OS controls. It is not a sandbox: the agent may access the user's files, credentials, network and verifier according to its native authority. Delegraft does not enforce a push or merge prohibition inside the client. The CLI currently has no approval forwarding; an agent requiring interactive approval may fail or time out. Native and Sandboxed remain separate, stricter future profiles.
