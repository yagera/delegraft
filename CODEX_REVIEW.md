# Codex review package

HEAD: current branch HEAD (see `REPOSITORY_STATUS`/`git rev-parse HEAD`)
Branch: `feat/opencode-transport-storage`
PR: #1, Draft
Status: Linux protected-egress PoC, standalone service isolation, separate
authenticated OpenCode identity and one protected live E2E passed. This is not a
general authorization and not Preview readiness.

## Architecture

```text
MCP SDK / CLI
  -> TaskManager (state, policy, digest-bound review)
  -> ProtectedOpenCodeAdapter
  -> bubblewrap network namespace + owned cgroup lease
  -> sandbox loopback bridge
  -> Unix-socket EgressBroker (trusted host)
  -> pinned allowlisted destination
  -> OpenCode provider (live) or local mock provider (tests)
  -> black-box verification controller
  -> apply / rollback
```

Observe is the default. Trusted Local is explicitly non-sandboxed. Sandboxed
uses the protected adapter only when capabilities preflight succeeds; no
fallback to Trusted Local.

## Critical code

- `src/delegraft/egress.py` — destination policy, pinned DNS, HTTP forwarding,
  opaque CONNECT, allowlist and private Unix socket.
- `src/delegraft/egress_bridge.py` — sandbox-side TCP-to-Unix bridge.
- `src/delegraft/sandbox_launcher.py` — starts bridge then execs OpenCode.
- `src/delegraft/adapters/protected_opencode.py` — bwrap/cgroup/identity mount,
  proxy environment, process cleanup.
- `src/delegraft/mcp_server.py` — protected profile selection and fail-closed
  preflight; direct adapter construction MVP limitation.
- `src/delegraft/cgroups.py` — owned cgroup lease, intent/active marker,
  stale-owner recovery; ambiguous records are untouched.
- `src/delegraft/verification.py` — Linux black-box controller and digest binding.
- `src/delegraft/platform/filesystem.py` — POSIX mode checks; Windows ACL is
  explicitly not claimed as private.
- `src/delegraft/platform/capabilities.py` — detected/available/runtime-verified
  separation; read-only doctor makes no protected-security claim.

## Security boundaries

- Worker has no host network route; only loopback bridge to the broker.
- Broker rejects IP literals, localhost, IPv6, unlisted hosts/ports, private
  upstreams and arbitrary CONNECT.
- Separate identity uses its own HOME/XDG roots and `--standalone`; the main
  OpenCode managed service is untouched.
- Workspace, identity, runtime scripts, broker socket and OpenCode binary are
  the only mounted host artifacts; no host HOME, SSH, Codex DB, Docker socket,
  other projects or Delegraft state.
- HTTPS CONNECT is opaque. Destination allowlist does not inspect TLS content
  or prevent exfiltration through an allowed destination.
- A worker-readable provider credential is not protected from that worker.
- Windows/macOS protected execution is not implemented.

## Known limitations / blockers

1. Separate identity is authenticated (`OpenCode Personal stored`); one live
   generation with `opencode/deepseek-v4.1-flash-free` passed. This authorizes
   only that synthetic run, not general use.
2. One real-provider protected E2E passed; evidence is in
   `docs/development/protected-live-e2e.md`. Attempt/session IDs and broker
   connection counts were not fully emitted by the harness.
3. No independent security audit.
4. Egress broker is a PoC; no redirect/body-DLP/volume policy; CONNECT opaque.
5. cgroup intent/active crash window and same-user interference remain.
6. Windows ACL backend partial; macOS/Windows protected backends planned.
7. Command-mode verifier is unprotected; protected path requires blackbox.
8. ACP production remains disabled; MCP approval is not human consent.

## Reproduce

```sh
.venv/bin/python -m unittest tests.test_egress -v
.venv/bin/python -m unittest tests.test_services -v
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check <configured file list>
.venv/bin/mypy --check-untyped-defs --follow-imports=silent --ignore-missing-imports <configured file list>
```

`tests/test_egress.py` uses a local mock provider and actual OpenCode 2.4.4
inside bubblewrap. It does not call a real model. The authenticated identity is
not used by tests. It checks direct host port,
public IP, DNS, outside-file access, broker denial, malformed/oversized requests,
cgroup cleanup and TaskManager acceptance.

## Questions for independent review

1. Does the Unix-socket broker plus network namespace actually prevent all
   direct egress paths, including redirects, IPv4/IPv6, DNS and proxy bypass?
2. Is pinned destination resolution sufficient, or is a protocol-aware
   egress broker required for the Preview?
3. Is the `--standalone` service isolation sufficient for multiple identities
   and sessions, or must managed service lifecycle be modeled?
4. Does `ProtectedOpenCodeAdapter` mount the minimum host artifacts? Review the
   identity mount and worker-readable credential disclosure.
5. Is cgroup recovery safe against forged/ambiguous records and PID reuse?
6. Is the Windows ACL fail-closed semantics correct for core Windows operation?
7. What evidence is still required before Personal Developer Preview?
8. What must be changed before any PR merge to `main`?

## Provider evidence

The separate identity is authenticated (`OpenCode Personal stored`). The catalog
lists `opencode/deepseek-v4.1-flash-free`. Official OpenCode Console
documentation lists its inference endpoint as
`https://opencode.ai/inference/openai/v1/chat/completions` (host
`opencode.ai:443`). This is documented endpoint evidence, not a runtime request;
the current allowlist should use only `opencode.ai:443` until another required
destination is proven. Entitlement is not proven until explicit live generation.

## Live E2E status

The one consented synthetic run passed: task `d27d21942695404db37b03abbb8e01a5`,
verification 0, diff `print(0)` → `print(42)`, apply/rollback digest
`9bc0078c...`, no lingering worker/bridge/cgroup observed, main service
unaffected. It is not a general live authorization. Further live runs require
new consent.

- user-authenticated separate identity;
- exact provider host/port allowlist from actual configuration;
- explicit user consent for model, call count, budget, timeout, files and risks;
- one synthetic-repository MCP SDK client run through TaskManager, protected
  adapter, broker, real provider, blackbox verification, acceptance, apply and
  rollback;
- sanitized evidence including last-step/aggregate/unknown usage, no secrets.

Codex was not invoked for this work.
