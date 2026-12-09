# Roadmap and long-term requirements

This document records the long-term product direction. Nothing below is implemented unless the current status or code says so. Personal Developer Preview security gates take precedence over every item here.

## Current milestone: Personal Developer Preview

Secure, bounded, independently verified delegation on a synthetic repository, with explicit consent, protected verification, process containment and reproducible evidence. See `docs/PERSONAL_PREVIEW.md`.

## Orchestration

- Universal Agent Bridge for Codex, OpenCode and other compatible agents.
- Universal Orchestrator Adapter with session creation, continuation, prompts, streaming, tool events, explicit approvals, cancellation, model/reasoning selection, usage, history and recovery.
- Transports: MCP, ACP, CLI, SDK and HTTP API, with capability negotiation rather than assumed parity.
- Smart Model Routing and a Model/Provider Registry with independent client, provider, transport, role, profile and provenance.
- Budget Controller with explicit free/paid policy, hard limits and no automatic paid fallback.
- Task Observer, Review & Repair and Session Manager on the shared domain core.

## Context Intelligence

- Context Compiler and Semantic Filter.
- ContextFreeze and Schema Lens.
- Semantic Deduplication and Adaptive Context Budget.
- Integrity Guard with provenance and safe bypass.
- Cache Planning.
- Project Memory and Failure Knowledge Base.

## Optimizer ecosystem

- Optimizer Registry with compatibility, fallback, provenance and trust boundaries.
- Candidate integrations: Graphify, Ponytail, RTK, Semble, Headroom, Memory MCP Server and other compatible tools.
- Exact repositories, capabilities, APIs, licences and data access must be verified before integration.
- Third-party optimizers require documented trust and data-access boundaries; no optimizer receives user data by default.

## Adaptive intelligence

- Adaptive Optimization Engine.
- Optimizer Interaction Graph.
- ROI Engine and Benchmark Engine.
- Ablation Studies and Counterfactual Replay.
- Evidence-Based Optimization and Safe Adaptive Rollout.
- Drift Detection and Cross-Agent Learning.

The primary economic metric is full attributable cost per successfully completed task, including optimization, orchestration, review, repair and retries. Unknown usage is reported as unknown, not zero.

## User interfaces

- Full Delegraft TUI with prompt entry, project/model/session management, live events, diff, review, repair, approvals, apply/undo, cancellation, context, memory, usage, budgets and security views.
- Delegraft Studio web UI with the same shared core, API and state.
- Prompt Studio with templates, history, versioning, role instructions, context comparison, provenance and prompt-injection defenses.
- Project, session, task, benchmark, economics and security dashboards.

All interfaces must use one domain core, Task Manager, event stream and persistent state. No UI may bypass policies, approvals or budgets.

## External frontend integration

- Universal API Gateway.
- OpenAI-compatible API with streaming.
- Virtual Model Profiles.
- Open WebUI Connector and compatibility with other external frontend clients.
- Conceptual profiles: Delegraft Auto, Economy, Balanced, Maximum Quality, Coding and Research.

Open WebUI must not be forked or made a mandatory dependency. Delegraft Studio remains the primary professional interface. The OpenAI-compatible API does not replace the specialized Delegraft API for tasks, approvals, Git operations and agent control. Provider terms and third-party licences must be respected.

## Sequencing

1. Close Personal Developer Preview security and evidence gates.
2. Stabilize the shared task/API/event core and protected execution profile.
3. Add the TUI and Delegraft Studio on the shared core.
4. Add the Universal Orchestrator Adapter and model/provider registry.
5. Add Prompt Studio, context intelligence, benchmarking and adaptive optimization.
6. Add the external API gateway and OpenAI-compatible surface after authorization and policy boundaries are defined.

No UI, gateway or optimizer implementation should begin before the Preview gates in `docs/PERSONAL_PREVIEW.md` are met.

## Cross-platform requirements

Every future subsystem must be designed for Linux x86_64/ARM64, macOS Apple
Silicon/Intel, Windows x86_64 and architectural Windows ARM64 compatibility.
Optimizer Registry entries must declare supported platforms and architectures,
required executables, optional dependencies, security requirements, supported
agent runtimes and version ranges. An optimizer unavailable on the current
platform is excluded from strategies; it must not crash the application.

Base installation must not require Docker, Node.js, root or administrator
privileges. Optional backends (bubblewrap/cgroup, macOS sandbox/VM, Windows Job
Objects/AppContainer, WSL2, Hyper-V) are capability-detected and fail closed.
Distribution targets: pip, pipx, uv tool, Python wheels, optional Homebrew on
macOS/Linux, optional WinGet/Scoop on Windows and standalone binaries where
justified. No release artifacts are produced during Preview.
