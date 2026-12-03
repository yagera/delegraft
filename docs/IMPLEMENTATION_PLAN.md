# Implementation plan

1. Establish domain contracts, dependency and security decisions, and reproducible development setup.
2. Implement bounded JSONL parsing and OpenCode subprocess lifecycle; preserve raw usage and do not assume cache token semantics.
3. Add SQLite persistence and recovery without automatic replay, isolated worktrees, policies, and independent verification.
4. Add asynchronous MCP operations, review and bounded repair, then test Codex-to-OpenCode end to end in a synthetic repository. Do not dogfood before security and bridge acceptance.
