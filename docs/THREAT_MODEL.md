# Threat model

Agent output, repository contents and external events are untrusted. Risks include prompt injection, access outside workspace, symlink escapes, command injection, secret disclosure, unbounded logs and duplicate execution after restart. Run structured subprocess arguments without a shell; validate paths and policies, bound retained data, and never execute model-provided commands without authorization. Worktrees do not restrict filesystem or network access. No isolation guarantee is currently implemented.

Native execution relies on the selected client's permissions and uses its existing authentication. It is not a security boundary: shell commands and a shared background service may retain host privileges. Default-deny external access, no push or merge, approval handling and subprocess ownership must be verified before it is enabled. Never treat user consent as proof of these controls. Sandboxed is a separate, OS-enforced profile. Observe stays the default.
