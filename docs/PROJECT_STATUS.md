# Project status

Implemented: initial Python package, lifecycle transition rules and adapter protocol. Experimental components are listed below.

Tested: see session report; no live bridge test yet.

Planned: task orchestration, configuration, MCP, workspace isolation, independent verification, repair, budgets and security enforcement. No release criteria are met merely by this bootstrap. No sandbox has been implemented.

Bootstrap verification: editable installation succeeded with pip build isolation in a fresh project venv; three unittest lifecycle checks passed; doctor detected Codex, OpenCode and Git on PATH. An initial install without build isolation failed because the venv lacked setuptools. No live agent execution or MCP test was run.

Phase B in progress: experimental OpenCode JSONL adapter enforces per-event and total output limits, streams unknown events unchanged, uses a subprocess group, and handles timeout and cancellation. The doctor accepts explicit executable paths and inspects OpenCode help for JSON and session flags. SQLite storage provides compare-and-swap state transitions, idempotent event keys, pagination and explicit interrupted-task recovery. These pieces are not yet integrated into a task manager or MCP bridge.

Verification: 11 unit tests passed. A controlled live adapter run in a temporary Git repository returned step_start, text DELEGRAFT_OK and step_finish using the configured OpenCode model; Git status remained clean. This was a no-tools prompt, not a coding task, sandbox test, or Codex-to-MCP integration. Subprocess isolation does not restrict filesystem or network access; the OpenCode client may use its own service. No cache-token normalization is performed.

Further Phase B components: typed agent configuration supports explicit user/project/override precedence; a detached Git worktree can be created only from a clean repository with HEAD; tracked diff and changed path collection are available. An advisory single-host owner lock and a trusted-command verification helper were added. These components are not wired into an execution manager, MCP or security boundary. Untracked file contents are not yet included in diff. Worktrees are retained and no automatic cleanup is implemented.

Verification: 17 unittest tests passed, including synthetic Git worktree isolation, dirty-tree rejection, lock contention, verification failure and timeout. A minimal bubblewrap user-namespace process ran successfully; no OpenCode sandbox, credential isolation, tool restrictions or end-to-end delegation was verified. The verification helper truncates returned output but currently has no disk-usage limit on temporary output.

Current integration: an experimental MCP stdio server exposes list_agents, delegate_task and get_task_status. Worker execution through MCP is intentionally denied until isolation is verified. The experimental TaskManager holds the ownership lock for its lifetime, performs recovery under that lock, creates a worktree and persists only allowlisted event types. It is not yet a complete orchestration service: workspace metadata, verification, review and repair are not wired up. Untracked regular files now appear in collected diff. Verification output is drained with bounded memory rather than stored in an unbounded temporary file.

Verification: 20 automated tests passed, including a real MCP SDK stdio initialize/list/call and a synthetic task using a fake adapter. A separate Codex 0.171.0 session discovered delegraft/list_agents but its tool invocation was denied because the session required MCP approval while its approval policy was never. OpenCode 2.4.4 --version worked in bubblewrap with an empty HOME and no network; authenticated model use and containment of tools are unverified. No real coding delegation, independent task verification or review has been achieved.

Current iteration: observe, experimental and sandboxed profile names and fail-closed checks were introduced; MCP only uses observe and cannot launch workers. The manager now persists workspace metadata, runs an explicitly supplied trusted verification command, persists its exit status, and records an explicit review decision atomically with the state transition. Acceptance requires verification exit 0. MCP exposes result, bounded diff and combined review tools. The lifecycle was tested with a fake adapter only; repair continuation and actual worker execution remain unsupported.

A bubblewrap probe with an isolated PID namespace, empty HOME and disabled networking could see its mounted workspace but not a synthetic file outside it or the user's home. OpenCode 2.4.4 in standalone mode with empty HOME and disabled networking timed out after 15 seconds. With networking enabled, empty HOME and a deny-all tools configuration, a no-tools prompt exited 1 with an error event; the exact error and its cause were not recorded. These observations do not validate permissions, authentication, process cleanup or network confinement. 23 automated tests passed; the MCP SDK tests exercised discovery and status calls. Interactive Codex approval remains pending.

The user confirmed interactive Codex MCP list_agents reported observe, opencode, cli-jsonl and execution disabled. Native execution is accepted as an architectural option in ADR-003, not an available backend: explicit consent, approved project and verified client policy are required by the preliminary profile contract. Existing MCP remains observe-only. Adapter error events now fail execution rather than permitting a false success if the process exits zero.

A sanitized repeated sandbox probe returned OpenCode error type provider.free-limit, HTTP 429; no credential content or provider response was recorded. This is a real provider limit response for that run, not proof of a permanent limit or of the previous failure's cause. No actual coding task or repair was performed. 25 automated tests passed.

The manager now captures syntactically valid external session IDs on a best-effort basis; continuation and repair are not implemented or live-tested.
