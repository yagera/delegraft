# Personal Developer Preview acceptance

The preview is not ready until all of these are demonstrated. The status below
is evidence-based; a planned or historical observation is not a pass.

| Criterion | Status | Evidence / remaining gap |
| --- | --- | --- |
| Codex connection without unintended global changes, with explicit per-project consent. | Partial | `codex_connection.py` previews, requires confirmation, backs up and refuses unmanaged entries. No per-project consent record; automated tests use fixtures, not a live Codex session. |
| A live repair that resumes the intended worker session, re-verifies and reviews. | Partial | `TaskManager.continue_task` reuses the recorded session and deterministic tests cover the lifecycle. The live repair is historical; there is no reproducible live evidence. |
| Explicit application of accepted changes with base, integrity, conflict and dirty-tree checks; a safe rollback procedure. | Implemented, with residual races | `apply.py` checks Git common dir, base, clean/ignored paths, digest, symlinks and `git apply --check`; tests cover apply and exact rollback. Concurrent filesystem races remain. |
| Reliable cancellation, recovery without automatic replay, and controlled ownership. | Partial | Private control socket, owner lock, state recovery and cgroup lease recovery exist. Trusted Local command-mode verification and detached processes still need stronger containment. |
| Independent verification protected from modification by the worker. | Not met for command mode; protected path available | Black-box verification runs a trusted controller with read-only workspace and no network, bound to the patch digest. Command-mode verification runs in the host and is not protected. |
| Basic protection against secret disclosure in events, storage, logs and outputs. | Partial | Events are minimized, identifiers hashed, state files private and common secret patterns withheld. This is not complete DLP; legacy databases, prompts, approvals and verifier outputs need threat-specific review. |
| Clear installation, commands and limitations. | Partial | `docs/development/workflow.md`, README and handover contain commands and limitations. Documentation is being synchronised with the current implementation. |

Trusted Local is not a sandbox and does not satisfy protected-profile
requirements. Preview readiness is not v0.1.0 readiness. Regular dogfooding
additionally requires mitigation of critical verifier, process and secret risks.
A stable public release requires the full security hardening and independent
audit in THREAT_MODEL.md.

Do not weaken these criteria or enable production ACP/native/sandboxed execution
to claim readiness without explicit user consent and independent review.

A Linux Personal Preview may be completed before macOS and Windows protected
backends are available. Such a Preview must be described as Linux-specific and
must not be presented as cross-platform. Full cross-platform status is in
`docs/COMPATIBILITY.md`.
