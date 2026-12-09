# OpenCode transport observations

| Capability | CLI JSONL | ACP |
| --- | --- | --- |
| Sessions | `--session` continuation confirmed in a live repair | Installed 2.4.4 initialize reports loadSession and resume; empty session creation and reload worked without a model; no live prompt continuation tested |
| Permission requests | Not forwarded by Delegraft; stdin closed | Documentation describes allow once, always and reject; experimental Task Manager and MCP path requires an explicit once/reject option; tested only against a fake peer, not enabled by the production launcher |
| Cancellation | Process-group cancellation; detached children not guaranteed | Experimental adapter sends session/cancel on timeout or cancellation; not verified against a live task |
| Streaming and tools | JSONL events; output is bounded | Session updates are queued in memory; the experimental adapter forwards only update types, not complete content |
| Usage | Numeric step observations, completeness and semantics uncertain | Documentation provides usage; not implemented or validated |
| Errors | Process exit and error events classified generically | JSON-RPC errors; detail deliberately withheld |
| Provider compatibility | Existing OpenCode authentication; model-dependent | Documentation says existing credentials; isolated unauthenticated initialize, empty session creation and reload tested |
| Stability | Installed CLI 2.4.4 tested | ACP interface experimental in Delegraft; installed `opencode acp` rejects `--standalone` despite other subcommands supporting it |

References: https://opencode.ai/docs/cli/acp/ and https://agentclientprotocol.com/ . This table distinguishes documented support from locally tested behavior. Do not enable ACP execution until process ownership, full streaming, human-approval provenance, cancellation and recovery are verified. The MCP response tool does not itself prove a human made the selection.

## Current decision

Production ACP remains disabled. The MCP `respond_approval` tool is not
evidence of human consent. A pre-declared Restricted Preview is evaluated in
`docs/development/restricted-preview.md`; it cannot substitute for an
externally enforced filesystem/network boundary and is not a Preview solution in
the current environment.
