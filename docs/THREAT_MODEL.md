# Threat model

Agent output, repository contents and external events are untrusted. Risks include prompt injection, access outside workspace, symlink escapes, command injection, secret disclosure, unbounded logs and duplicate execution after restart. Run structured subprocess arguments without a shell; validate paths and policies, bound retained data, and never execute model-provided commands without authorization. Worktrees do not restrict filesystem or network access. No isolation guarantee is currently implemented.
