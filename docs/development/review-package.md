# Independent review package

This package is intentionally compact. It points reviewers to evidence rather
than repeating the full repository.

## Scope

- Cross-platform platform abstraction layer and capability detection.
- Linux cgroup containment and stale-lease recovery.
- Protected black-box verification integration.
- Private state/state-file handling.
- Execution profile and AgentConfig integration.
- Usage telemetry separation.
- Documentation, compatibility matrix and CI matrix.

## Changed modules

| Module | Review focus |
| --- | --- |
| `src/delegraft/platform/` | contracts, capability truthfulness, backend selection, imports on non-Linux |
| `src/delegraft/platform/filelock.py` | POSIX/Windows lock correctness; no `fcntl` import on Windows |
| `src/delegraft/platform/filesystem.py` | POSIX mode/uid checks; Windows ACL partial backend |
| `src/delegraft/platform/process.py` | POSIX process groups vs Windows tree termination |
| `src/delegraft/cgroups.py` | intent/active marker, owner identity, forged-record handling, crash window |
| `src/delegraft/state.py` | private state before SQLite, DB/WAL/SHM/lock modes, Windows portability |
| `src/delegraft/verification.py` | trusted controller, read-only/no-network child, digest binding |
| `src/delegraft/manager.py` | policy gate, containment recovery, blackbox verification, telemetry |
| `src/delegraft/adapters/opencode.py` | containment launch, process termination, Windows `.py` path |
| `src/delegraft/adapters/acp.py` | process termination; ACP remains experimental |
| `src/delegraft/mcp_server.py` | profile selection, fail-closed containment, local IPC gating |
| `src/delegraft/cli.py` | config/blackbox flags, state validation, platform doctor |
| `src/delegraft/ownership.py` | portable lock delegation |

## Trust boundaries

- Observe is default; Trusted Local is explicit and not an OS sandbox.
- Protected profiles must fail closed when containment/sandbox/network
  capabilities are absent. No automatic fallback.
- The black-box verifier is the only protected verification path; command mode
  is Trusted Local convenience.
- State and verifier artifacts must not be worker-writable in a protected mode.
- Windows/macOS ACL, sandbox and network backends are not verified yet.
- A green CI install/import job is not a security proof.

## Security-sensitive questions for independent review

1. Does `recover_leases()` ever risk killing a process not solely owned by
   Delegraft, including forged markers, PID reuse, active owners and the
   intent/active crash window?
2. Are POSIX file mode/uid checks and Windows `icacls` usage sufficient for the
   claimed state guarantees? What must be narrowed?
3. Does black-box verification actually prevent worker influence over the
   controller, cases, workspace and pass/fail decision? What residual races
   remain?
4. Is `TRUSTED_LOCAL` policy still explicitly non-sandboxed and fail-closed?
5. Are Windows imports and process/lock/IPC paths genuinely portable, or only
   untested surface?
6. Does the platform capability report ever claim a guarantee it has not probed?
7. Is the cross-platform CI matrix meaningful, and which skips must be treated
   as unverified security rather than success?
8. What is the acceptable P0.5 egress/credential boundary for Linux Preview?

## Evidence

- Local: 104 tests passing (Linux, including real bubblewrap/cgroup).
- Hosted quality CI: fewer tests with explicit capability skips.
- `scripts/e2e_preview.py`: deterministic MCP → task → verification failure →
  repair → acceptance → apply → rollback; not a model call.
- Negative tests: state symlink/mode/prompt-output, cgroup forged/active/crash,
  external-file/network/detached-child, fake verification report.
- Compatibility matrix: `docs/COMPATIBILITY.md`.
- Platform audit: `docs/development/platform-audit.md`.

## Known limitations

macOS and Windows protected backends are planned, not implemented. Windows ARM64
has no runner. Linux authenticated OpenCode still lacks an externally enforced
egress/credential boundary. ACP is experimental and MCP approval is not human
consent. Full DLP and independent audit remain open.

## Cross-platform CI result

On the current branch, `Platform` passes on Ubuntu (`91` tests, `10` skipped),
macOS Apple Silicon (`107`, `26` skipped), macOS Intel (`107`, `26` skipped)
and Windows x86_64 (`109`, `55` skipped). The Windows run exposed and fixed a
real bug: Git subprocesses inherited MCP stdin and could hang; `workspace._git`
now uses `stdin=DEVNULL`, a non-paging environment and `GIT_TERMINAL_PROMPT=0`.
Worktree registration comparison is path-normalized. macOS `/var` vs
`/private/var` canonicalization was fixed in tests.

Protected execution remains Linux-only; macOS/Windows jobs prove portable
core/CLI/MCP/SQLite/Git behavior, not sandbox security.

## Protected egress PoC and review fixes

New files: `src/delegraft/egress.py`, `src/delegraft/egress_bridge.py`,
`src/delegraft/sandbox_launcher.py`,
`src/delegraft/adapters/protected_opencode.py`, `tests/test_egress.py`.

Security-sensitive questions:

- Does the Unix-socket broker truly prevent direct IP, DNS, IPv6, localhost,
  redirect and proxy-bypass destinations? The deterministic tests cover the
  broker and a real bubblewrap/OpenCode mock path, but not a live provider.
- Is the sandbox-side bridge trustworthy and immutable? It is bind-mounted
  read-only, but the same-user worker can connect to it; the broker still owns
  the destination allowlist.
- HTTPS CONNECT is opaque. The allowlist controls the destination, not the
  encrypted payload or exfiltration volume.
- Does `ProtectedOpenCodeAdapter` mount only the workspace, identity, runtime,
  broker socket and executable? It uses `--unshare-all`, cgroup lease, no user
  HOME and no host network. A real identity and live provider still require
  user authorization.
- `WindowsFilesystemSecurity.private_regular_file` now fails closed instead of
  claiming ACL privacy. Windows ACL verification remains a separate task.
- Capability detection now separates detected/available/runtime-verified and
  reports no runtime security guarantee in read-only doctor.

Review status: protected live E2E not run; separate identity not authenticated;
no independent audit.

## OpenCode service isolation addition

`opencode --standalone auth list` was verified under the isolated identity
environment while the user's main managed service remained on its original
port. The selected Delegraft path uses `--standalone` for auth and protected
execution; no second managed service or shared port is required. `tests/test_services.py`
checks this regression. `tests/test_egress.py::ProtectedCommandTests` checks
that the protected command uses `--standalone`, mounts `/identity` rather than
the host HOME, and contains no `--server` URL.
