# OpenCode transport observations

| Capability | CLI JSONL | ACP |
| --- | --- | --- |
| Sessions | `--session` continuation confirmed in a live repair | Installed 2.4.4 initialize reports loadSession and resume; empty session creation and reload worked without a model; no live prompt continuation tested |
| Permission requests | Not forwarded by Delegraft; stdin closed | Documentation describes allow once, always and reject; transport test requires an explicit option, not yet integrated with Task Manager or MCP |
| Cancellation | Process-group cancellation; detached children not guaranteed | Protocol supports cancellation; not verified against a live task |
| Streaming and tools | JSONL events; output is bounded | Session updates are queued in memory by the experimental transport; task-manager integration and secret filtering remain unimplemented |
| Usage | Numeric step observations, completeness and semantics uncertain | Documentation provides usage; not implemented or validated |
| Errors | Process exit and error events classified generically | JSON-RPC errors; detail deliberately withheld |
| Provider compatibility | Existing OpenCode authentication; model-dependent | Documentation says existing credentials; isolated unauthenticated initialize, empty session creation and reload tested |
| Stability | Installed CLI 2.4.4 tested | ACP interface experimental in Delegraft; installed `opencode acp` rejects `--standalone` despite other subcommands supporting it |

References: https://opencode.ai/docs/cli/acp/ and https://agentclientprotocol.com/ . This table distinguishes documented support from locally tested behavior. Do not enable ACP execution until process ownership, streaming, approvals, cancellation and recovery are integrated and verified.
