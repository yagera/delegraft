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

## Cross-platform support matrix

Statuses are evidence-based. VERIFIED means the named path was exercised on that
platform; skipped security tests are not evidence.

| Capability | Linux x86_64 | Linux ARM64 | macOS Apple Silicon | macOS Intel | Windows x86_64 | Windows ARM64 |
| --- | --- | --- | --- | --- | --- | --- |
| Wheel installation / CLI | VERIFIED | NOT TESTED | VERIFIED (CI) | VERIFIED (CI) | VERIFIED (CI) | PLANNED |
| MCP STDIO core | VERIFIED | NOT TESTED | VERIFIED (CI) | VERIFIED (CI) | VERIFIED (CI) | PLANNED |
| OpenCode CLI adapter | PARTIAL (deterministic + historical live) | NOT TESTED | PARTIAL (deterministic) | PARTIAL (deterministic) | PARTIAL (deterministic) | PLANNED |
| Codex connection | PARTIAL (fixtures; live historical) | NOT TESTED | PARTIAL (fixtures) | PARTIAL (fixtures) | NOT TESTED (POSIX-specific fixture) | PLANNED |
| ACP | EXPERIMENTAL (fake peer only) | EXPERIMENTAL | EXPERIMENTAL (fake peer) | EXPERIMENTAL (fake peer) | UNSUPPORTED (POSIX fixture) | PLANNED |
| Git worktree | VERIFIED | NOT TESTED | VERIFIED (CI) | VERIFIED (CI) | VERIFIED (CI) | PLANNED |
| SQLite state/recovery | VERIFIED | NOT TESTED | VERIFIED (CI) | VERIFIED (CI) | VERIFIED (CI) | PLANNED |
| Trusted Local execution | PARTIAL (host authority, cgroup) | NOT TESTED | UNSUPPORTED until containment | UNSUPPORTED until containment | UNSUPPORTED until containment | PLANNED |
| Protected black-box verification | PARTIAL (one live sandboxed E2E against the free model; deterministic evidence retained) | NOT TESTED | UNSUPPORTED | UNSUPPORTED | UNSUPPORTED | PLANNED |
| Worker process containment | VERIFIED locally (cgroup v2) | NOT TESTED | PLANNED (POSIX group only) | PLANNED | PLANNED (Job Objects) | PLANNED |
| Filesystem isolation | PARTIAL (bubblewrap) | PARTIAL | PLANNED | PLANNED | PLANNED (AppContainer/VM) | PLANNED |
| Network isolation | PARTIAL (offline bubblewrap only) | PARTIAL | UNSUPPORTED | UNSUPPORTED | UNSUPPORTED | PLANNED |
| Credential isolation | UNSUPPORTED | UNSUPPORTED | PLANNED (Keychain) | PLANNED | PLANNED (Credential Manager) | PLANNED |
| Crash-time recovery | PARTIAL (owned cgroup recovery) | NOT TESTED | PLANNED | PLANNED | PLANNED (Job Objects) | PLANNED |
| Sandboxed profile | EXPERIMENTAL / fail closed | EXPERIMENTAL | PLANNED | PLANNED | PLANNED | PLANNED |

Windows ARM64 is an architectural target: dependencies and wheels must be
checked, but no CI runner or real execution evidence exists yet. A successful
Python import on a platform is not OS support. macOS sandbox/VM and Windows
Job Object/AppContainer backends require separate negative tests before any
security claim.

## Current test evidence

Local Linux: 116 tests (including real bubblewrap/cgroup probes and the protected egress mock PoC).
Platform CI on the current branch:

- Ubuntu: 92 tests, 12 skipped.
- Windows x86_64: 110 tests, 58 skipped (POSIX-only tests).
- macOS Apple Silicon: 108 tests, 28 skipped.
- macOS Intel: 108 tests, 28 skipped.

The hosted Linux runner does not expose the same cgroup/bubblewrap capabilities
as the development host, so it skips those tests. Windows/macOS skips include
POSIX shell, Unix-socket and Linux sandbox tests. These skips are explicit and
are not security proof. The deterministic fake E2E is platform-independent in
principle; protected black-box verification remains Linux-only until a
macOS/Windows sandbox backend exists.

### Why the earlier local/CI count differed

The earlier 98 local tests versus 79 hosted-quality tests was not random: 19
real-process tests are skipped at class level on a hosted runner without the
required bubblewrap/cgroup capabilities — 16 in `test_isolation`, 2 in
`test_opencode.ContainmentTests`, and 1 deterministic E2E in
`test_e2e_preview`. Seven further tests are individually skipped. The current
platform layer adds six tests, so local Linux is 104 and Ubuntu platform CI is
85 (the same 19 class-level skips). Windows and macOS add POSIX-shell, Unix-socket
and Linux-sandbox skips; the exact counts are above. None of these skips is a
security pass.
