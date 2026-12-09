# Project vision

Delegraft is an open-source, agent-agnostic orchestration and adaptive performance engineering platform. Its goal is to reduce attributable cost per successful task while maintaining or improving quality. It is not a model API proxy, IDE, or replacement coding agent.

Future interfaces include a Textual terminal UI (`delegraft tui`) and a local web dashboard (`delegraft dashboard`). They are planned, not implemented. Both must expose the same task lifecycle, permissions, approvals, budget limits and events as CLI and MCP.

Delegraft Studio is the planned local development environment, not merely a monitoring dashboard. A user should be able to select a project and agents, enter a prompt, interact with an orchestrator and complete planning, implementation, review and application from TUI or Web UI. External Codex, OpenCode and other MCP clients remain supported. These capabilities are planned, not implemented.

The long-term requirement set, including Universal Agent Bridge, context
intelligence, optimizer ecosystem, adaptive intelligence, TUI/Studio and the
external API gateway with an optional Open WebUI connector, is recorded in
`docs/ROADMAP.md`. Those surfaces are planned and must not bypass the shared
core, policies, approvals, budgets or Preview security gates.
