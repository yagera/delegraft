# Compatibility

Python 3.12+ is targeted. Local observations: Codex 0.171.0 and OpenCode 2.4.4. The installed OpenCode run help exposes JSON output and session selection; flags and output must be rechecked across versions. ACP and server API are future transport candidates. See https://opencode.ai/docs/cli/ and https://git-scm.com/docs/git-worktree.

OpenCode 2.4.4 local help advertises --standalone and --session. Current official OpenCode V2 documentation describes an ordered permissions format and a shared background server by default; neither permission enforcement nor standalone termination has been validated by Delegraft. Documentation may not match the installed build. A local bubblewrap user-namespace probe succeeded, but client authentication and agent tool containment remain untested. See https://opencode.ai/docs/permissions/ and https://opencode.ai/docs/cli/.

MCP Python SDK 1.30.0 supports the experimental stdio server and client handshake. Codex 0.171.0 discovered its tools using temporary CLI configuration; a call was denied under the observed noninteractive approval policy. OpenCode --version runs under bubblewrap with empty HOME and unshared networking; this does not establish authenticated execution or a safe agent sandbox.

OpenCode 2.4.4 was probed under bubblewrap with an empty HOME. Network-disabled standalone execution timed out; a network-enabled no-tools request produced an error event and exit status 1. No credential files were inspected or mounted. The reason for the error was not captured; no claim about authentication requirements follows from this observation. Codex 0.171.0 help advertises interactive -a on-request and CLI MCP configuration overrides; interactive approval has not yet been confirmed.

User confirmed interactive Codex list_agents returned observe, opencode, cli-jsonl and execution_enabled false. A repeat standalone OpenCode 2.4.4 bubblewrap probe with an empty HOME and networking returned structured error type `provider.free-limit` and HTTP status 429; this applies to that request and does not establish a permanent quota condition or the cause of the earlier unrecorded error. No credentials were mounted or inspected. OpenCode documentation describes external-directory access as permitted by default and notes shell uses host authority: https://opencode.ai/docs/permissions/ .

A single live OpenCode 2.4.4 run using existing authentication and the requested model completed with DELEGRAFT_OK, exit 0. No tools were requested. A separate isolated debug-config probe detected a project opencode.json; it did not test effective permissions. MCP lifecycle integration has only been tested with a fake adapter.

The OpenCode inference API documents its billed token buckets separately: input excludes cache reads/writes and output includes reasoning (https://opencode.ai/docs/console/api/inference/). That documentation does not establish identical semantics or complete delivery for every CLI JSONL version. The current CLI transport therefore preserves separate observed fields and does not claim an authoritative total. A reported zero cost is not proof of unlimited or permanently free access.

OpenCode 2.4.4 advertises `opencode acp`; official ACP documentation describes allow-once, allow-always and reject permission responses (https://opencode.ai/docs/cli/acp/). OpenCode's documented server permission routes are experimental (https://opencode.ai/docs/api). Delegraft's current JSONL adapter implements neither approval forwarding mechanism.

On the checked Linux host, the cgroup filesystem root was not writable but the current delegated cgroup permitted creating a child and using cgroup.kill. This is environment-specific; the offline runner fails closed when it cannot create an owned cgroup. OpenCode 2.4.4 `models` exposed the configured free identifier during a read-only discovery probe. It does not authorize or configure paid fallback.

## Current observations (2026-12-09)

OpenCode 2.4.4 `debug paths` derives data/config/cache/state from `XDG_*`
directories, and `auth login` is available. `acp` exposes `--login` but not
`--standalone`; the ACP path remains experimental and is not selected by the
production launcher. The installed CLI exposes `run --format json`, `--session`,
`--standalone`, `--auto` and `--worktree`; Delegraft does not use `--auto`.

The checked host supports bubblewrap network/PID namespaces and an owned cgroup
v2 child, but unprivileged `unshare -Urn` failed to write a uid map and no
enforced userspace egress gateway is available. Trusted Local therefore keeps
host network authority; this is not a protected profile.
