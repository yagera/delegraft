# Decisions

## ADR-001: Domain-independent modular monolith

Status: accepted. Keep orchestration contracts independent of MCP and agent clients. Start with the confirmed OpenCode CLI JSON transport; evaluate ACP and server transports separately. This limits coupling while avoiding a distributed deployment.

## ADR-002: Explicit verification

Status: accepted. Worker claims cannot establish success. Independent checks and review are required. No automatic merge.
