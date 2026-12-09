# Protected provider access: implementation decision

The preferred first protected profile is an independently authorized OpenCode instance with its own XDG data and configuration directories, created specifically for Delegraft. It must not mount the user's existing OpenCode database, HOME, SSH files, Codex credentials, or Docker socket. Authentication must be explicitly initiated by the user after the isolation and network boundaries are ready. A worker-readable credential is extractable by that worker; a dedicated account or scoped credential limits blast radius but does not make it secret from the worker.

| Approach | Benefits | Unresolved constraints |
| --- | --- | --- |
| Separate OpenCode authorization | Uses a supported client login flow, no database copying, supports session storage inside a dedicated data directory. | Free-model eligibility, Go entitlement, account scoping and actual 2.4.4 behavior inside the planned sandbox are unverified. A worker that can read the credential can exfiltrate it through any allowed network destination. |
| Credential broker or proxy | Can keep a provider credential outside a worker and restrict destinations if separately enforced. | No compatible broker protocol or request-level authorization has been demonstrated for the installed OpenCode/provider combination; merely setting proxy environment variables does not enforce egress. |
| Separate provider API credential | Potentially narrows account authority and is independently revocable. | Availability and support for the requested free model and future Go subscription are unknown; a credential readable by the worker remains extractable. Paid use requires explicit authorization and budget. |

OpenCode 2.4.4 local help confirms `auth login` and `--standalone` as global flags for the auth command. Its `acp` help omits standalone, and the previously recorded invocation rejected the flag. This does not establish ACP process isolation, free-model compatibility, or safe reuse of the existing account. Current upstream [provider](https://opencode.ai/docs/cli/providers/) and [network](https://opencode.ai/docs/network/) documentation may describe a later release.

The first implementation should use a separate user-created provider identity only after an OS-enforced egress boundary, cgroup crash recovery, trusted verifier separation and a validated human-consent path exist. The credential location must be private and excluded from workspace, events, logs, backups and repository. Network access must be enforced outside the worker, including DNS and proxy bypass prevention; a host allowlist alone is not a guarantee against exfiltration to an allowed endpoint. No live authorization or paid fallback is enabled by this decision. If the requested free model cannot be used with a separate identity, record the provider's actual error and obtain an explicit user decision rather than switching models.

## Implementation status and the current blocker

Local inspection of OpenCode 2.4.4 confirms that `debug paths` derives data,
config, state and cache from `XDG_*` directories, and that `acp` advertises
`--login` but not `--standalone`. A separate identity can therefore be prepared
with private XDG roots without copying the user's OpenCode database:

```sh
export DG_ROOT=/absolute/private/delegraft-identity
mkdir -m 700 -p "$DG_ROOT"/{home,config,data,state,cache}
HOME="$DG_ROOT/home" \
XDG_CONFIG_HOME="$DG_ROOT/config" \
XDG_DATA_HOME="$DG_ROOT/data" \
XDG_STATE_HOME="$DG_ROOT/state" \
XDG_CACHE_HOME="$DG_ROOT/cache" \
opencode auth login
```

The user must run this interactively; do not put credentials in chat or copy the
user's existing database. After authentication, inspect only non-secret paths
with `opencode debug paths` under the same environment.

The blocker is network enforcement. Delegraft has an offline bubblewrap runner
and an owned cgroup lease, but no externally enforced provider destination
allowlist. On the checked host:

- `bwrap --unshare-all` removes network access and is covered by negative tests;
- unprivileged `unshare -Urn` failed to write its uid map;
- `nft`/`iptables` would require host privileges that Delegraft does not have;
- no userspace network proxy or veth helper is available in the project;
- setting `HTTP_PROXY` or other environment variables is not an enforcement
  boundary.

An authenticated worker with host networking therefore remains unprotected
against credential exfiltration and arbitrary egress. P0.5 cannot be completed
without either an externally enforced network gateway/broker or an explicit
user decision to change the Preview criteria. Until then, protected live OpenCode
execution must remain disabled and Trusted Local remains an explicit,
non-sandboxed experiment.

## Egress options considered

| Option | Security | Installation | Portability | Root / privileges | Current fit |
| --- | --- | --- | --- | --- | --- |
| bubblewrap `--unshare-net` | Strong no-network boundary for the child | Already available on the checked host | Linux only | None for user namespaces; host must allow them | Works for offline verification, not for a remote model |
| Linux network namespace + nftables allowlist | Strong if rules and DNS are controlled | Needs a privileged network setup or delegated netns | Linux only | Usually root or extra capabilities | Not available to unprivileged Delegraft; no verified fixture |
| slirp4netns | Rootless user-mode networking; allowlist needs additional policy | Package not installed | Linux only | None | Candidate, but no entitlement/egress allowlist and not installed |
| passt/pasta | Rootless user-mode networking | Package not installed | Linux only | None | Candidate; same allowlist gap |
| Local proxy/broker outside the worker | Potentially cross-platform; credential can stay outside the worker | Must be implemented and trusted | Potentially all | None if local user-level | No compatible OpenCode request-level broker demonstrated; proxy env is not enforcement |
| Unix-socket transport | Strong local boundary if the provider supports it | Must be implemented | POSIX; Windows named pipes differ | None | OpenCode does not expose a compatible socket API |
| VM/container backend (Docker, WSL2, Hyper-V, Virtualization.framework) | Strongest candidate boundary | Heavy; Docker socket and VM management add risk | Platform-specific | Usually extra service/VM | Optional execution backend, not a base requirement |
| macOS sandbox/VM | Candidate | macOS-specific APIs/frameworks | macOS only | Varies | No verified implementation |
| Windows Job Object/AppContainer/WFP | Candidate | Windows APIs | Windows only | Varies | No verified implementation |

Common logic must be platform-neutral: an allowlisted destination policy,
credential source, consent and audit model, plus a fail-closed capability
check. Enforcement belongs to a backend. Setting `HTTP_PROXY`, `HTTPS_PROXY` or
similar variables is never sufficient.

## Minimal PoC result (deterministic, no provider or credentials)

A trusted Unix-socket egress broker and a sandbox-side loopback bridge were
implemented and exercised with installed OpenCode 2.4.4 and a local mock
OpenAI-compatible provider. The flow is:

```text
OpenCode in bwrap network namespace
  -> 127.0.0.1:18080 bridge in sandbox
  -> /run/egress.sock (trusted host broker)
  -> pinned mock-provider.test upstream
```

The child network namespace has no host route. The broker accepts only exact
allowlisted `host:port` destinations, rejects IP literals, localhost, IPv6,
unlisted hosts, private upstream resolutions and arbitrary CONNECT tunnels.
The test also verifies that a host mock port and a synthetic host file are not
reachable/visible from the sandbox. HTTP is used for the mock; HTTPS CONNECT is
implemented as an opaque tunnel and cannot inspect encrypted content.

This is a PoC, not a live-provider authorization. The separate identity has now been authenticated interactively with
`opencode --standalone auth login`; the main service was untouched. The
`opencode/deepseek-v4.1-flash-free` catalog entry is available, but entitlement
is not proven until an explicit live generation. Official Console documentation
lists the inference endpoint as
`https://opencode.ai/inference/openai/v1/chat/completions` (host
`opencode.ai:443`).

## Current implementation files

- `src/delegraft/egress.py` — trusted broker, exact destination policy,
  HTTP forwarding and opaque CONNECT tunnels;
- `src/delegraft/egress_bridge.py` — sandbox-side TCP-to-Unix bridge;
- `src/delegraft/sandbox_launcher.py` — starts the bridge then execs OpenCode;
- `src/delegraft/adapters/protected_opencode.py` — bubblewrap/cgroup/egress
  adapter, separate identity mounts, black-box verification remains external;
- `tests/test_egress.py` — broker negatives and real OpenCode mock-provider
  sandbox test.

## Service discovery and login conflict

The initial `auth login` attempt failed because it used the managed OpenCode
service on port 49374, already owned by the user's main service. The separate
identity must use `--standalone` for authentication and protected execution.
This was verified with `--standalone auth list` while the main service stayed
untouched. See `docs/development/opencode-services.md`.
