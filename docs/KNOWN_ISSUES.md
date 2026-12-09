# Known issues

Personal Developer Preview and v0.1.0 are not ready. Trusted Local is not an OS sandbox: the worker can have the user's filesystem, credential, shell and network authority. Delegraft does not enforce a ban on worker push or merge. Command-mode verification can be read or changed by the worker; comparing patch digests before and after verification does not protect the verifier or eliminate host races. Protected black-box verification uses a trusted controller and isolated child, but only for selected deterministic cases. Secret-pattern detection blocks a few obvious diff patterns but is not complete DLP; raw Store APIs are not redacted.

An experimental offline bubblewrap and cgroup v2 runner has negative tests for external-file visibility, networking, symlink escape, detached children and fake verification reports. Protected worker execution for authenticated OpenCode is not integrated. Safe provider authorization, enforced egress, resource limits and a full security audit remain open. No isolation guarantee follows for Trusted Local.

OpenCode 2.4.4 ACP initialize was checked with an isolated HOME. An experimental adapter, waiting_for_approval state and explicit MCP response path are integrated and tested against a fake peer, but are not selectable by the production launcher. Real permission requests, human approval forwarding, complete streaming, cancellation and authenticated ACP sessions remain unverified. The installed ACP subcommand rejects `--standalone`. CLI JSONL approval requests are not forwarded and can time out.

CLI cancellation uses a private local socket and tests cover normal cancellation. Trusted Local worker execution is now placed in an owned cgroup lease, and detached children inside that lease are terminated. A shared OpenCode background service, a process that escapes the cgroup before termination, and a manager crash before the lease is recorded remain concerns. Recovery never automatically replays tasks. Worktree cleanup is clean-only and may refuse ignored files.

Codex connection commands preview by default and require explicit confirmation to edit a user-selected file; they preserve unmanaged entries and create private backups. They cannot eliminate races with unrelated non-cooperating config writers. No global user config was changed in development tests.

Explicit apply/rollback are experimental and cannot eliminate concurrent filesystem or worker races. Existing accepted tasks without a verification-bound digest cannot be applied through the CLI. Usage observations remain partial: CLI streams can omit steps, event IDs and counter semantics vary, and reported step sums are not authoritative totals. Historic tasks lack per-step observations. Subscription usage, full cost, reliable total token usage and complete tool counts are unknown. No savings claim is justified. Model/provider registry, TUI and dashboard are planned, not implemented.

The offline sandbox combines bubblewrap with an owned cgroup v2 lease and is tested locally, but it does not handle authorized model access, crash-time orphan discovery without a recorded lease, or production security policy. The ACP approval path is not enabled by the production launcher and has not been tested with a real agent permission request. A rate-limited task with a recorded session can be manually retried once on the same model; this does not implement a general budget controller and has not been live-tested. Codex config updates are opt-in and backed up, but non-cooperating writers may race with the final replacement.

ACP empty session creation/reload and queued session updates exist in the experimental transport, but actual worker prompts, approval delivery, complete usage, cancellation and integration with Task Manager remain unverified. A lifecycle probe observed one direct child exit after client close; it cannot rule out detached or shared services. The cgroup launcher joins its lease before `exec`, but robust crash-time orphan identification, safe provider authorization and approved network routing remain open.

Experimental ACP permission responses are explicit API calls, but the MCP response tool cannot establish that the choice came from a human rather than an agent. The production launcher does not enable ACP. Before enabling it, establish a trusted human approval channel, handle sensitive request details, and verify process/service isolation, cancellation and recovery. `docs/development/restricted-preview.md` concludes that the current environment cannot provide an enforced egress boundary for authenticated OpenCode.

Experimental cgroup lease records are now recovered at TaskManager startup only when the recorded owner is inactive and the cgroup path, identifier and inode match. Invalid, forged or active-owner records are left untouched. A crash between the intent marker and the active inode record can leave an untracked group; same-user interference and path races are not fully prevented. `delegraft doctor --state-dir` remains read-only.

New event payloads are minimized at the Store boundary, but existing SQLite databases and WAL files are not retroactively scrubbed. Other data paths, including prompts, approval details, verifier output, patches and configuration, still require a complete threat-specific secret-handling review. Hashing untrusted identifiers does not prevent all information leakage. State directories and SQLite/WAL/SHM/lock files are now validated and private, but existing public state directories fail closed rather than being migrated.

Ruff formatting and mypy gates cover an incremental subset, not the complete repository. Existing files outside that subset require migration and type annotations. GitHub Actions is configured and green on the current branch, but the hosted runner reports skipped cgroup/bubblewrap tests. It is not evidence of real-process containment on that host.

Experimental offline verification uses read-only mounts and no network. It is integrated as the black-box verification mode: the trusted controller compares bounded output and exit status and binds the result to the patch digest. It is not a general test suite or semantic-correctness proof; the program can hard-code selected cases or exploit untested behavior. External same-user processes can still alter host-side artifacts. The user's complete OpenCode database is not mounted or copied into the sandbox; safe scoped authorization and enforced provider-only egress remain unresolved.

The black-box verification mode requires `--verification-mode blackbox --blackbox-program ... --blackbox-cases ...` and fails closed when bubblewrap/cgroup isolation is unavailable. It is not enabled by default. Command-mode verification remains a Trusted Local convenience and is not protected from the worker.

A separate OpenCode identity is the preferred protected-provider approach, but no such account has been created or tested. Its credential would still be available to any worker process permitted to read it, and network access to a provider may enable exfiltration. Neither a destination allowlist nor a proxy environment variable alone establishes safe credential handling. The currently available user namespace/network tooling on the development host could not be used to build an enforced egress boundary.

Cross-platform support is in progress. Linux has the only verified protected
execution backend. macOS and Windows have portable core paths and fail-closed
capability detection, but no validated sandbox/network/credential backend.
Windows ACL handling is implemented as a partial `icacls` backend and is not
verified; Windows Job Objects, named pipes, Credential Manager and WFP are
planned. macOS Keychain, sandbox/VM and containment backends are planned.
Windows ARM64 is an architectural target without a CI runner or real evidence.
Do not treat a green install/import job as a security guarantee.

The protected egress PoC is deterministic and mock-only. It proves that
installed OpenCode 2.4.4 honors an HTTP proxy and can reach a trusted
Unix-socket broker through a sandbox loopback bridge, while direct host/network
and a synthetic outside file are unavailable. It does not prove live provider
authentication, credential safety or complete HTTPS content control. CONNECT is
an opaque tunnel; an allowed TLS destination may still permit exfiltration. The
separate OpenCode identity has not been authenticated.

The Windows filesystem backend now refuses to claim ACL privacy in
`private_regular_file`; `icacls /inheritance:r` does not remove every
pre-existing explicit ACE. Windows protected modes remain fail-closed and
Windows ACL verification is a separate task. Read-only capability detection
reports `runtime_verified=()`; detected bubblewrap/cgroup dependencies are not
security guarantees.
