# Requirements

The initial bridge must persist tasks and attempts separately from external sessions, validate transitions, collect bounded events and artifacts, support timeout and cancellation, and require independent verification and review. Configuration priorities are CLI, project, user, defaults. Never auto-merge or push. Unknown usage is unknown, not zero. No model output can alter policy. Worktree isolation is not a sandbox; enforcement depends on actual execution environment capabilities.

Long-term orchestration, context, optimizer, adaptive-intelligence, UI and
external-frontend requirements are in `docs/ROADMAP.md`. Observe remains the
default; protected profiles fail closed; unknown usage is reported as unknown,
not zero.

## Cross-platform requirements

Linux x86_64/ARM64, macOS Apple Silicon/Intel, Windows x86_64 and architectural
Windows ARM64 compatibility are target requirements, not secondary ports. Basic
CLI, MCP, configuration, state, SQLite, Git worktree, apply/rollback and fake
adapter operation must not require Docker, WSL2, Linux or administrator rights.
Platform-specific isolation may require an optional backend and must be detected
by `delegraft doctor`. Protected profiles fail closed when a required capability
is unavailable; there is no automatic Sandboxed-to-Trusted-Local fallback.
