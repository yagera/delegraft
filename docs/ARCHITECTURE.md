# Architecture

A modular monolith keeps the domain independent of transports, clients, and providers. Interfaces call orchestration, which depends on domain contracts; infrastructure implements those contracts. Agent client, model, provider, transport, role, execution environment, policy, task, attempt, external session, artifact and evaluation are distinct concepts. MCP is an interface, not the core.

The planned bridge uses an adapter registry, persistent task/event store (SQLite WAL), workspace and artifact managers, policy and budget checks, independent verification, review and bounded repair. Capability negotiation must reject unsupported operations explicitly. Observe, assist and control levels describe actual client capabilities, not assumed access to its full context.

Future boundaries: context compiler and integrity guard preserve provenance and allow safe bypass; project memory is versioned and isolated; observer monitors execution; optimizer registry records compatibility and fallback; adaptive decision and ROI engines account for optimization and review cost; interaction graph, drift detection, transfer learning, failure database, benchmark engine and safe rollout remain research and development work. Future interfaces include SDK, REST, ACP, TUI and dashboard.
