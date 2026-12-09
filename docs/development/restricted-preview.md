# Restricted Preview approval proposal

Status: proposal only. Production ACP remains disabled. This document does not
change the criteria in `docs/PERSONAL_PREVIEW.md`.

## Problem

An MCP call to `respond_approval` is not evidence that a human approved an
action. The current ACP path is tested only against a fake peer, and the
installed OpenCode ACP subcommand does not accept `--standalone`. A production
approval channel must not depend on an agent being able to call the same MCP
tool that records approval.

## Proposed mode: Restricted Preview

A future protected profile with a fixed, pre-declared action policy rather than
interactive per-action approval:

### Allowed

- Read files under the task workspace.
- Edit or create regular files under the task workspace.
- Run the trusted black-box verifier outside the worker.
- Continue the same worker session for bounded repair.

### Denied

- Any shell/tool execution outside the workspace.
- Reading the user's HOME, SSH files, Codex credentials, OpenCode database,
  Docker socket, other projects, the trusted verifier or Delegraft state.
- Any external network destination except a separately enforced provider
  endpoint, if one is ever approved.
- Git push, merge, remote changes, package publication and releases.
- Approval of actions not in the pre-declared policy.
- Permanent/always grants.

## Required guarantees

- Filesystem and network boundaries enforced outside the worker, not only by
  OpenCode permission configuration.
- A trusted controller, not the worker, decides verification pass/fail.
- The worker cannot modify the verifier, policy or approval state.
- Process containment in an owned cgroup with crash recovery.
- Any unavailable boundary fails closed.
- Approval and policy decisions are auditable without storing secrets.

## Limitations that remain

- A worker-readable provider credential can be exfiltrated through an allowed
  destination. A credential broker and egress policy are not implemented.
- OpenCode 2.4.4 permission decisions are not proof that file, shell or network
  operations are blocked.
- The current black-box verifier checks selected deterministic cases only; it is
  not a general test-framework or semantic-correctness guarantee.
- The worker may hard-code selected outputs or exploit untested behavior.

## Can this be used for Personal Preview without weakening criteria?

**No, not in the current environment.** An authenticated remote model needs
network access, while an enforced destination allowlist is not implemented. A
mode that shares the host network would not satisfy the Preview requirement for
network and credential protection. Enabling ACP or Restricted Preview before an
externally enforced egress path exists would weaken the agreed criteria.

The acceptable next step is to keep production ACP disabled, use Trusted Local
only with explicit consent as an explicitly non-sandboxed experiment, and
implement the protected execution/egress decision separately with independent
review. Any reduction of the Preview criteria requires explicit user consent.
