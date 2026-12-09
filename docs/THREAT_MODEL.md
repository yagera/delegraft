# Threat model

Agent output, repository contents and external events are untrusted. Risks include prompt injection, access outside workspace, symlink escapes, command injection, secret disclosure, unbounded logs and duplicate execution after restart. Run structured subprocess arguments without a shell; validate paths and policies, bound retained data, and never execute model-provided commands without authorization. Worktrees do not restrict filesystem or network access. No production agent isolation guarantee is currently implemented.

Native execution relies on the selected client's permissions and uses its existing authentication. It is not a security boundary: shell commands and a shared background service may retain host privileges. Default-deny external access, no push or merge, approval handling and subprocess ownership must be verified before it is enabled. Never treat user consent as proof of these controls. Sandboxed is a separate, OS-enforced profile. Observe stays the default.

Trusted Local is explicitly opted into by the user for one project, but Git worktree does not limit the worker's host access. The worker and verifier run with user authority; an external verifier is independent of model claims but is not protected from the worker. Delegraft cannot prevent the worker from using network, altering other files, reading credentials or pushing using native tools. OpenCode approval requests are not forwarded by the current noninteractive transport; do not assume they are approved or handled. Standalone process termination does not guarantee containment of detached processes.

## Mandatory security hardening and audit

The stable public release requires an independent audit and demonstrable filesystem/process isolation, protection of HOME, SSH keys, credentials, API tokens and user files, least-privilege workers, controlled network, enforceable shell/tool/external-directory restrictions, and prevention of unauthorized Git push and merge. Protect verifier artifacts and policy configuration from workers. Address prompt injection through files, context, memory and tools; use scoped provider authorization and ensure cancellation contains descendants. Filter secrets from logs, telemetry, memory and caches; audit agent actions and run negative security tests. Assess permissions and trust of third-party MCP servers, adapters and optimizers, and protect the dependency supply chain. Before regular dogfooding, address unprotected verification, uncontrolled children and unsafe secret handling. Until then Trusted Local is an explicitly consented experiment; protected profiles fail closed and Observe remains the default.

The experimental offline Linux runner combines bubblewrap mount, network and PID namespaces with a per-execution cgroup v2 lease. It exposes a writable workspace and read-only system executables, not HOME or an external verifier, and has no network. Local tests exercise external-file invisibility and termination of one detached child. It fails closed if cgroup delegation is unavailable. This is not yet a production agent sandbox: provider authorization, approved network routing, resource limits, crash-time orphan discovery and comprehensive adversarial review remain unsolved. Trusted Local is unaffected and retains its documented host authority.

Experimental offline cgroup leases can record an identifier and cgroup inode in a private state directory for read-only inspection. The inspector refuses symlink marker files and does not kill processes. This metadata is not proof of ownership against an adversary with the same UID, and a crash before recording can leave an untracked group. Automated crash cleanup remains unavailable; this mechanism does not protect Trusted Local or authenticated OpenCode execution.

## Current implementation additions (2026-12-09)

The state directory is validated before SQLite opens, and the database, WAL,
SHM and lock files are private. Existing public or symlinked state directories
fail closed. This protects task metadata from other local users under normal
filesystem semantics, but not from the same user or root, and it does not scrub
legacy databases.

Protected black-box verification runs each selected case in a separate
bubblewrap/cgroup process with a read-only workspace and no network; the trusted
controller outside the child compares output and exit status and binds the
result to the patch digest. This is not a general test suite, semantic proof or
protection against a worker hard-coding the selected cases. Command-mode
verification remains Trusted Local only and is not protected from the worker.

Trusted Local worker execution is placed in an owned cgroup lease. Timeout and
cancellation kill the cgroup, and stale leases are recovered at TaskManager
startup only after strict identifier, path, inode and inactive-owner checks.
Invalid or active-owner records are untouched. A shared OpenCode background
service, processes that escape before lease entry, a crash before the active
marker is written, and same-user interference remain risks.

No authenticated OpenCode filesystem/network isolation or externally enforced
egress policy is implemented. A worker-readable credential remains extractable.
P0.5 is blocked on a separately authorised identity and an external network
boundary; environment proxy variables and client permission decisions are not
treated as enforcement.

## Cross-platform trust boundaries

The domain core and task lifecycle are portable, but security guarantees are
capability-specific. Linux uses bubblewrap/cgroup v2 for offline sandboxing and
containment. macOS and Windows currently have no implemented protected execution
backend; protected profiles must fail closed rather than silently fall back to
Trusted Local. Windows ACLs and reparse points are not equivalent to POSIX
uid/mode checks; the Windows filesystem backend is partial until verified.
Unix-domain-socket cancellation is POSIX-only; Windows base operation must not
depend on it.

A successful import, CLI start or CI job is not evidence of filesystem, network
or credential isolation. Each platform requires its own negative tests before
any claim of protected execution. Docker, WSL2, Hyper-V and Virtualization
frameworks are optional candidate backends, not base-installation requirements.

The platform dependency map is `docs/development/platform-audit.md` and the
evidence matrix is `docs/COMPATIBILITY.md`.

## Egress broker PoC boundary

The experimental protected path places the worker in a bubblewrap network
namespace with no host route and exposes a loopback bridge to a trusted Unix
socket broker. The broker pins allowed destinations at startup, rejects IP
literals/localhost/IPv6/unlisted hosts/private resolutions, and is not a
general TCP proxy. Deterministic tests use a local mock provider; this is not a
live provider authorization.

HTTPS CONNECT is opaque: TLS content, redirects and data volume inside an
allowed TLS session cannot be inspected by the broker. The allowlist bounds the
destination, not exfiltration through that destination. A worker that can read
the provider credential can still use it; the separate identity must be
authenticated by the user and its credential exposure disclosed. No live test
has been authorized. macOS/Windows protected backends are absent.
