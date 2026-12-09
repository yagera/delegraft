# Project vision

Delegraft is an open-source, agent-agnostic orchestration and adaptive performance engineering platform. Its goal is to reduce attributable cost per successful task while maintaining or improving quality. It is not a model API proxy, IDE, or replacement coding agent.

Future interfaces include a Textual terminal UI (`delegraft tui`) and a local web dashboard (`delegraft dashboard`). They are planned, not implemented. Both must expose the same task lifecycle, permissions, approvals, budget limits and events as CLI and MCP.

Delegraft Studio is the planned local development environment, not merely a monitoring dashboard. A user should be able to select a project and agents, enter a prompt, interact with an orchestrator and complete planning, implementation, review and application from TUI or Web UI. External Codex, OpenCode and other MCP clients remain supported. These capabilities are planned, not implemented.

The long-term requirement set, including Universal Agent Bridge, context
intelligence, optimizer ecosystem, adaptive intelligence, TUI/Studio and the
external API gateway with an optional Open WebUI connector, is recorded in
`docs/ROADMAP.md`. Those surfaces are planned and must not bypass the shared
core, policies, approvals, budgets or Preview security gates.

## Product identity

Tagline: **Delegate intelligently. Optimize continuously.**

Delegraft is an open-source, agent-agnostic orchestration and adaptive
performance engineering platform. Its core concept is:

```text
Orchestrate -> Measure -> Optimize -> Validate
```

Delegraft improves the work of existing AI agents rather than merely replacing
their interfaces. The product value is lower cost per successful task, less
redundant context, fewer manual repairs, higher reproducibility, independent
verification, adaptive strategy selection and measurable efficiency. Do not
claim savings, quality improvements, popularity or uniqueness without evidence.

## Universal agent teams

Users must eventually be able to create arbitrary teams: Claude-only,
Codex-only, OpenCode-only, Kimi-only, Qwen-only, local-only, mixed and fully
custom. They choose agent count, roles, models, providers, runtimes, reasoning
settings, instructions, context policies, budgets, permissions, execution
policies, sequential or parallel execution, review and repair workflows.

Keep these entities separate: Agent, Model, Provider, Runtime, Transport, Role,
Session, Task and Attempt. One provider/model may serve multiple independent
agents with different roles when technical and provider terms allow it. No
mandatory dependency on OpenCode, Codex or one AI provider.

Candidate integrations include Codex, Claude Code, OpenCode, Cursor, Kimi CLI,
Qwen Code, Gemini CLI, Aider, Cline, Roo Code and custom agents; OpenAI,
Anthropic, OpenAI-compatible APIs, DeepSeek, Qwen, Mistral, Kimi, GLM, Gemini,
OpenRouter, Ollama, LM Studio, llama.cpp, vLLM, SGLang and custom inference
servers. Every integration requires verified interfaces, capabilities,
licences, authentication and provider constraints. No support claim before
implementation and verification.

## Interfaces

One core serves Delegraft Web Studio, Desktop, TUI, CLI, IDE integrations,
Universal API Gateway, MCP, ACP and SDK. Web Studio runs locally and opens in
the browser. Desktop Studio is a future Linux/macOS/Windows application. TUI is
a full working environment, not only monitoring. Users must be able to enter
prompts, choose projects/models/providers, create teams, run tasks, manage
workflows, observe agents, approve permissions, stop execution, inspect
changes, accept results and apply/rollback safely without requiring a separate
Codex or OpenCode interface.

A Universal API Gateway may support external interfaces such as Open WebUI when
compatibility is confirmed. A future outbound adapter layer must cover supported
ways to control Codex, Claude Code and other agents.

## Mission Control and design

A single structured event stream feeds real-time Mission Control: agent state,
model/provider/role, task, dependency graph, parallel execution, stages,
messages, actual tool calls, changed files, diff, tests, review, repair,
permission requests, tokens, cost, duration, errors, cancellation and recovery.
Never display invented internal model reasoning; use real events and available
summaries.

Planned interaction surfaces include Team Builder, Workflow Builder, Mission
Control, Context X-Ray, Prompt Studio, Strategy Lab, Agent Arena, Replay Studio,
Time Machine, Strategy DNA, Project Dashboard, Optimization Autopilot, Focus
Mode, Live Intervention, Agent Timeline, Session Recovery and Local Only Mode,
with Simple, Professional and Expert modes.

Delegraft Studio V3 is the visual reference: Carbon #141614, Graphite #1B1E1B,
Copper #E7A36C, Chalk #E9E9DF, Sage #A4BF94, original logo, professional
typography, compact navigation, Russian/English, light/dark themes, progressive
disclosure, restrained animation, responsive layout and no unnecessary nested
scrollbars. Do not overload the primary screen. UI implementation is not started.

## Ecosystem and priorities

Preserve plans for RTK, Graphify, Semble, Ponytail, Headroom, ContextFreeze,
Schema Lens, Semantic Filter and Memory MCP Server, plus Context Compiler,
Optimizer Registry, Adaptive Engine, ROI Engine, Interaction Graph, Integrity
Guard, Benchmark Engine, Evidence-Based Optimization, Safe Adaptive Rollout,
Drift Detection, Cross-Agent Learning, Counterfactual Replay, Failure Knowledge
Base and Project Memory. Verify identity, repository, licence, API, security,
platform compatibility and measurable benefit before each integration.

After Personal Developer Preview, priorities are: dogfooding Delegraft on
itself; simple installation/connection; minimal Benchmark Engine; first
measurable context optimizations; basic TUI; Web Studio/Mission Control; first
external users; ecosystem expansion based on measurements and feedback.

Primary metric: cost of a successfully completed, independently verified task
including all attempts, review, repair, verification and optimization. Secondary
metrics: success rate, observed tokens, cache usage, latency, manual
interventions, repair attempts, resource usage and time to verified result.
Compare vanilla, static optimization and adaptive optimization on reproducible
tasks. Never mix API cost, estimated cost, subscription usage and unknown cost.
