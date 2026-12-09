# Decisions

## ADR-001: Domain-independent modular monolith

Status: accepted. Keep orchestration contracts independent of MCP and agent clients. Start with the confirmed OpenCode CLI JSON transport; evaluate ACP and server transports separately. This limits coupling while avoiding a distributed deployment.

## ADR-002: Explicit verification

Status: accepted. Worker claims cannot establish success. Independent checks and review are required. No automatic merge.

## ADR-004: Private state and protected verification boundary

Status: accepted for implementation. State directories and SQLite/WAL/SHM/lock
files must be private and validated before opening. Protected verification runs
a trusted controller outside a read-only, networkless child and binds the
result to the patch digest. Command-mode verification is not a protected
boundary. Trusted Local worker execution is cgroup-contained but is not a
filesystem or network sandbox.
