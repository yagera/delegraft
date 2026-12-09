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

## Universal agent teams

The long-term product must allow arbitrary user-defined teams and workflows:
single-agent or multi-agent, mixed providers, different roles, models, runtimes,
reasoning settings, instructions, context policies, budgets, permissions and
execution policies. Sequential, parallel, review and repair execution must be
selectable. Preserve separate entities: Agent, Model, Provider, Runtime,
Transport, Role, Session, Task and Attempt. One provider/model may serve several
independent agents when technical and provider terms permit.

Potential integrations (not claims of support): Codex, Claude Code, OpenCode,
Cursor, Kimi CLI, Qwen Code, Gemini CLI, Aider, Cline, Roo Code, custom agents,
OpenAI/Anthropic APIs, OpenAI-compatible APIs, DeepSeek, Qwen, Mistral, Kimi,
GLM, Gemini, OpenRouter, Ollama, LM Studio, llama.cpp, vLLM, SGLang and custom
inference servers. Every integration requires verified official interfaces,
capabilities, licences, authentication and provider limits.

## Mission Control and visual product

One structured event stream feeds Web Studio, Desktop Studio, TUI, CLI, IDE and
API Gateway. Mission Control must show real agent state, model/provider/role,
task, dependency graph, parallel execution, stages, messages, tool calls,
changed files, diff, tests, review, repair, permission requests, tokens, costs,
duration, errors, cancellation and recovery. Never invent internal reasoning.

Planned interaction surfaces: Team Builder, Workflow Builder, Mission Control,
Context X-Ray, Prompt Studio, Strategy Lab, Agent Arena, Replay Studio, Time
Machine, Strategy DNA, Project Dashboard, Optimization Autopilot, Focus Mode,
Live Intervention, Agent Timeline, Session Recovery, Local Only Mode; Simple,
Professional and Expert modes.

Delegraft Studio V3 design reference: Carbon #141614, Graphite #1B1E1B, Copper
#E7A36C, Chalk #E9E9DF, Sage #A4BF94, original logo, professional typography,
compact navigation, Russian/English, light/dark themes, progressive disclosure,
subtle animation, responsive layout and no unnecessary nested scrollbars. UI
implementation is not started.

Web Studio is local-first and browser-based; Desktop Studio is a future
Linux/macOS/Windows app; TUI is a full agent workspace; all share the same core,
state, policy, approval and budget boundaries. An outbound adapter layer must
support verified control of Codex, Claude Code and other agents. Universal API
Gateway may connect Open WebUI when compatibility is verified.

## Optimization ecosystem

Keep plans for RTK, Graphify, Semble, Ponytail, Headroom, ContextFreeze, Schema
Lens, Semantic Filter and Memory MCP Server. Each integration requires verified
project identity, repository, licence, API, security, platform compatibility and
measurable benefit. Do not add an optimizer merely to increase integration count.
Preserve Context Compiler, Optimizer Registry, Adaptive Engine, ROI Engine,
Interaction Graph, Integrity Guard, Benchmark Engine, Evidence-Based
Optimization, Safe Adaptive Rollout, Drift Detection, Cross-Agent Learning,
Counterfactual Replay, Failure Knowledge Base and Project Memory.

## Product priorities after Preview

1. Dogfooding Delegraft on Delegraft.
2. Simple installation and connection.
3. Minimal Benchmark Engine.
4. First measurable context optimizations.
5. Basic TUI.
6. Web Studio and Mission Control.
7. First external users.
8. Ecosystem expansion based on measurements and feedback.

Primary economic metric: full attributable cost per successfully completed,
independently verified task, including attempts, review, repair, verification
and optimization. Secondary metrics: success rate, observed tokens, cache usage,
latency, manual interventions, repair attempts, resource usage and time to
verified result. Compare vanilla, static optimization and adaptive optimization
on reproducible tasks. Never present demonstration numbers as benchmark results;
never mix API cost, estimated cost, subscription usage and unknown cost.
