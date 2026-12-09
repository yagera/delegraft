# Architecture

A modular monolith keeps the domain independent of transports, clients, and providers. Interfaces call orchestration, which depends on domain contracts; infrastructure implements those contracts. Agent client, model, provider, transport, role, execution environment, policy, task, attempt, external session, artifact and evaluation are distinct concepts. MCP is an interface, not the core.

The planned bridge uses an adapter registry, persistent task/event store (SQLite WAL), workspace and artifact managers, policy and budget checks, independent verification, review and bounded repair. Capability negotiation must reject unsupported operations explicitly. Observe, assist and control levels describe actual client capabilities, not assumed access to its full context.

Future boundaries: context compiler and integrity guard preserve provenance and allow safe bypass; project memory is versioned and isolated; observer monitors execution; optimizer registry records compatibility and fallback; adaptive decision and ROI engines account for optimization and review cost; interaction graph, drift detection, transfer learning, failure database, benchmark engine and safe rollout remain research and development work. Future interfaces include SDK, REST, ACP, TUI and dashboard.

## Planned interfaces and registry

CLI, MCP, TUI and Web UI must use the same domain core, Task Manager and persistent state. A shared event stream and subscription API should expose task state changes and capability discovery without separate backend implementations. The planned Textual TUI covers model/profile selection, execution, events, diff, approvals, review, repair, cancellation and metrics. The planned local web dashboard uses FastAPI, React, TypeScript, Tailwind CSS, shadcn/ui and Apache ECharts, with SSE or WebSocket updates and views for projects, agents, tasks, code review, context, optimizers, memory, benchmarks, economics, security and settings. It must bind locally by default and include authentication, CSRF and unauthorized-request defenses. No UI may bypass policies or budgets.

A central model/provider registry should identify clients, models, providers, transports, roles and execution profiles independently, with capability discovery and versioned provenance. A selected profile can specify orchestrator, worker, reviewer, model, reasoning effort and budgets. The local example uses Codex gpt-6.1-terra at medium for orchestration/review and OpenCode opencode/deepseek-v4.1-flash-free for work; high is a user choice for difficult architecture and audit. Discover actual provider model IDs; do not infer paid model IDs. A paid fallback requires explicit consent and a configured budget; rate limits must remain visible and require controlled continuation. This registry and these interfaces are planned, not implemented.

## Delegraft Studio and orchestrators

A future Universal Orchestrator Adapter will support session creation and continuation, user prompts, streaming, tool calls, explicit approvals, cancellation, model and reasoning selection, usage observations, session history and recovery. This is separate from the current MCP bridge: an MCP client calling Delegraft does not give Delegraft control of that client. Capability negotiation must describe what each client and transport really support. Codex app-server is a candidate for interactive thread/turn events and approval requests; its local help in 0.171.0 marks it experimental. The Codex SDK and CLI are alternative integration levels and must be checked against the installed versions and authorization model. No orchestrator adapter is implemented. Official references: https://developers.openai.com/codex/app-server/ and https://developers.openai.com/codex/sdk/.

The planned Textual TUI supports multiline prompts, dialog history, project/model selection, plans, subtask and live agent events, diff, review, repair, approvals, apply/undo, cancellation, context, usage/budgets and session continuation. Planned slash commands are /model, /agent, /plan, /build, /review, /diff, /undo, /context, /memory, /optimize, /usage, /budget, /security, /resume and /settings; none exist yet.

The planned local Web UI, Delegraft Studio, supports full orchestrator conversation and Chat, Plan, Build, Debug, Review, Research, Refactor, Benchmark and Custom modes. Its planned sections are Development Workspace, Projects, Agents, Tasks, Live Monitor, Code Review, Prompt Studio, Context Explorer, Optimizers, Memory, Benchmarks, Economics, Security and Settings. It presents plans, delegation, worker state, verification, review and final changes. It must protect against CSRF, DNS rebinding, unauthorized requests and sensitive-data leaks, in addition to local authentication and policy enforcement.

Prompt Studio is a planned shared subsystem for CLI, TUI and Web: templates and user prompts, versioning/history, role instructions, context compilation, token estimates, original/optimized comparisons, reproducible experiments, reusable strategies, provenance, trust boundaries and prompt-injection defenses. Future integration points include Context Compiler, Benchmark Engine and Adaptive Optimization Engine. Prompt Studio and all interfaces use the same domain core, Task Manager, Session Manager, Model Registry, event stream and state source; none bypass permissions, approval or budgets.

## Current implementation boundaries

The current Preview implementation uses a private state directory (`state.py`),
SQLite persistence, detached Git worktrees, an OpenCode CLI JSONL adapter with
optional owned-cgroup containment, and a Task Manager that enforces
`ExecutionProfile` policy. Verification supports a trusted command (Trusted
Local only) and a protected black-box controller that runs selected cases in
bubblewrap with no network and a read-only workspace. A private control socket
handles cancellation; stale cgroup leases are recovered only when strictly
identified and their recorded owner is inactive.

Production ACP is not selected. Authenticated isolated OpenCode and enforced
provider egress are not implemented. The command-mode verifier is not protected
from a Trusted Local worker.

## Long-term product surfaces

The Universal Agent Bridge, Universal Orchestrator Adapter, context
intelligence, optimizer ecosystem, adaptive intelligence, TUI, Delegraft
Studio, Prompt Studio, Universal API Gateway and OpenAI-compatible external
frontend integration are planned. They must use the same domain core, task
manager, event stream and persistent state, and must not bypass policies,
approvals, budgets or security boundaries. The full requirement set and
sequencing are in `docs/ROADMAP.md`. Open WebUI is an optional connector, not a
fork or mandatory dependency; Delegraft Studio remains the primary professional
interface.

## Cross-platform architecture

`src/delegraft/platform/` is the platform abstraction layer. The domain core and
task lifecycle must not import POSIX-only modules directly. `factory.py` selects
backends from detected capabilities; `contracts.py` defines file locks,
filesystem security, process control, containment and local IPC. Linux cgroup and
bubblewrap code remains the Linux implementation. macOS and Windows backends are
selected only when implemented and verified; otherwise protected profiles fail
closed.

The design target is Linux x86_64/ARM64, macOS Apple Silicon/Intel, Windows
x86_64 and architectural Windows ARM64 compatibility. Docker, VM and WSL2
execution are optional backends, not base-installation requirements. The current
map is `docs/development/platform-audit.md`; the evidence matrix is
`docs/COMPATIBILITY.md`.

## Universal product core

The long-term core separates Agent, Model, Provider, Runtime, Transport, Role,
Session, Task and Attempt. CLI, MCP, ACP, SDK, TUI, Desktop, Web Studio and API
Gateway must use the same Task Manager, event stream, policy and persistent state.
Outbound orchestrator adapters are separate from the MCP bridge: an MCP client
calling Delegraft does not grant Delegraft control of that client. Capability
negotiation must describe actual support.

A single structured real-time event stream feeds Mission Control. It must expose
actual events and summaries, not invented model reasoning. User-defined teams,
mixed providers, sequential/parallel workflows, context policies, budgets,
permissions, approval and review are shared-core concerns, not UI-local logic.

Delegraft Studio V3 is the design reference (Carbon/Graphite/Copper/Chalk/Sage,
compact navigation, Russian/English, light/dark, progressive disclosure, no
unnecessary nested scrollbars). Web Studio is local-first; Desktop Studio is a
future cross-platform app; TUI is a full workspace. No UI bypasses policies,
approvals or budgets. All these surfaces remain roadmap requirements; no UI is
implemented in the current stage.
