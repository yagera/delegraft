# Platform dependency audit and abstraction map

This audit covers the current execution paths, not only string matches. The goal
is a single portable core with capability-selected backends.

| Area | File / function | Current mechanism | Supported OS | Portable interface | Remaining platform implementation |
| --- | --- | --- | --- | --- | --- |
| Task ownership lock | `ownership.py::OwnerLock` | `fcntl.flock` (previous), now file-lock backend | Linux, macOS, Windows | `platform/filelock.py::FileLock` | Windows lock verified only on CI, not locally |
| State directory/files | `state.py` | POSIX uid/mode/chmod, `O_NOFOLLOW` | Linux, macOS; Windows ACL partial | `FilesystemSecurity` | Windows ACL verification and reparse-point adversarial tests |
| Codex config edit | `codex_connection.py` | POSIX parent/file ownership, chmod, `O_NOFOLLOW` | Linux, macOS; Windows ACL partial | `FilesystemSecurity` | Windows ACL/reparse tests; backup semantics |
| Execution profile | `profiles.py`, `manager.py` | policy booleans and profile enum | all | `ExecutionProfile` + `require_execution` | platform capability evidence per profile |
| Worker containment | `cgroups.py::CgroupLease`, `recover_leases` | cgroup v2, `/proc`, `/sys/fs/cgroup`, inode, owner PID | Linux | `ContainmentBackend`, `ContainmentLease` | Windows Job Object backend; macOS containment backend |
| Worker launch | `adapters/opencode.py` | subprocess, process group, optional cgroup | all | `ProcessController`, `ContainmentBackend` | Windows Job Object; macOS process-tree containment |
| ACP launch | `adapters/acp.py` | subprocess, process group | all | `ProcessController` | Windows process-tree and named-pipe transport |
| Cancellation IPC | `control.py` | Unix domain socket, uid/mode | Linux, macOS | `LocalIPC` | Windows named pipe with ACL and token |
| Verification subprocess | `verification.py::verify` | POSIX process group + signals | POSIX; Windows via controller | `ProcessController` | Windows Job Object/process tree test |
| Protected verification | `isolation.py`, `verification.py::verify_blackbox` | bubblewrap, Linux namespaces, `/usr`, `/proc` | Linux | `SandboxBackend`, `NetworkIsolationBackend` | macOS sandbox/VM backend; Windows AppContainer/Job Object backend |
| Default state path | `mcp_server.py`, `platform/paths.py` | `Path.home()` + XDG | Linux, macOS, Windows | `PlatformPaths` | macOS/Windows path tests |
| Executable discovery | `cli.py::inspect_client`, `platform/executables.py` | `shutil.which` | all | `ExecutableDiscovery` | platform-specific Codex/OpenCode discovery tests |
| Git worktree | `workspace.py` | Git subprocess, paths | all with Git | portable wrapper | Windows path/case/reparse tests |
| Apply/rollback | `apply.py` | Git apply, symlink checks | all with Git | portable wrapper | Windows reparse/junction and case-insensitive tests |
| SQLite | `storage.py` | SQLite WAL, locking | all | `Store` | Windows WAL/permission tests |
| Temp files | `verification.py`, `cgroups.py`, `platform/paths.py` | `tempfile`, Linux `/tmp` in sandbox only | all/POSIX | `PlatformPaths`, `tempfile` | Windows temp ACL and macOS temp tests |
| Config/cache/log paths | `platform/paths.py` | XDG / Application Support / AppData | all | `PlatformPaths` | platform-specific integration tests |
| Credentials | none yet | OS-specific candidate only | all (planned) | `CredentialStorageBackend` (planned) | Keychain, Windows Credential Manager, scoped provider identity |
| Install/packaging | `pyproject.toml` | pip, Python 3.12 | all | wheel/entry point | wheels/standalone; Homebrew/WinGet/Scoop later |
| Tests | `tests/` | POSIX shells, `/proc`, chmod, Unix sockets | Linux/macOS/Windows | capability skips/backends | Windows/macOS specific security tests |

## Execution-path conclusions

- The task state machine, SQLite storage, MCP framing, Git worktree, apply/rollback and fake-adapter lifecycle are intended to be portable.
- Linux-specific security belongs behind containment/sandbox/network contracts. It is not part of the domain state machine.
- Windows must not import `fcntl`; the ownership lock now selects a Windows implementation.
- Windows must not depend on POSIX signals, Unix sockets, `/proc`, `/sys` or `chmod` as proof of security. Those paths are capability-gated or use a Windows backend.
- macOS has POSIX file locking, Unix sockets and process groups, but no implemented sandbox/network backend. Protected profiles fail closed.
- A successful Python import or CI job is not security verification. Each positive security claim requires a platform-specific negative test.

## Cross-platform CI evidence (2026-12-09)

The platform workflow runs Ubuntu, macOS Apple Silicon (`macos-15`), macOS Intel
(`macos-15-intel`) and Windows x86_64. On the current branch all four jobs pass
the core suite, CLI import, `delegraft doctor --json` and wheel build.

Observed results: Ubuntu 85 tests / 7 skipped, Windows 103 / 48 skipped, macOS
Apple Silicon 101 / 23 skipped, macOS Intel 101 / 23 skipped. Skips are
capability/OS-specific and are not security evidence. Local Linux additionally
runs real bubblewrap/cgroup tests (104 tests).

Windows exposed a real portability bug: Git subprocesses inherited the MCP stdin
and could hang; `workspace._git` now uses `stdin=DEVNULL`, `GIT_TERMINAL_PROMPT=0`
and a non-paging environment. Worktree registration comparison was made
case-insensitive and path-normalized. macOS exposed `/var` versus `/private/var`
path canonicalization in tests, which now use `resolve()`.
