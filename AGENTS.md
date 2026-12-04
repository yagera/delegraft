# Agent instructions

Read docs/PROJECT_STATUS.md and the relevant architecture or decision documents before changing a subsystem. Keep code, tests, documentation and public interfaces in English. Never read credentials or change global user configuration. Worktrees are not sandboxes; model claims are not verification. Update project status with actual test results.

## Git workflow

The orchestrator may commit and push to the project repository without further approval. Choose meaningful milestones and use atomic, professional English Conventional Commits; do not make empty or artificial commits, bundle unrelated changes, or commit every minor edit. Do not include AI attribution or advertising. Use the existing Git identity without changing it and preserve third-party authorship and license notices.

Before committing, inspect status, diff and staged files; stage only task-related changes and exclude others' unfinished work. Before pushing, run relevant tests, linters and type checks, and inspect the remote branch. Do not push known critical failures or failing required checks to main. Use separate branches for risky, experimental or large changes. Do not overwrite others' remote changes. Never force push, hard reset, clean -fd, rewrite published history or delete remote branches without explicit permission.

Never publish secrets, credentials, personal absolute paths, local configuration, databases, private logs, virtual environments or temporary artifacts. Do not change repository visibility, publish packages, create releases or stable tags without separate authorization and applicable acceptance criteria.

Codex is responsible for orchestration, architecture, independent review and deciding on commits and pushes. Delegated workers do not push to the main repository; local commits in isolated branches require task policy permission. Unreviewed worker changes must not automatically enter main.

## Mandatory security hardening

Security hardening and an independent audit are release requirements. Observe is the default; protected profiles fail closed. Trusted Local requires explicit consent and disclosure of host-level authority. Before regular dogfooding, mitigate critical risks including unprotected verification, orphan processes and secret handling. Define data and trust boundaries before adding third-party optimizers. Do not remove or weaken these requirements without user consent. See docs/THREAT_MODEL.md and docs/ACCEPTANCE_CRITERIA.md.
