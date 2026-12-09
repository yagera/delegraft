# Protected live E2E evidence

Date: 2026-12-10
Status: PASSED once under explicit user consent. This is not a general
authorization for real projects or further live runs.

## Parameters

- Model: `opencode/deepseek-v4.1-flash-free`
- Provider: OpenCode
- Identity: separate private identity under the user's local share directory
- Execution profile: Sandboxed
- Network allowlist: `opencode.ai:443` only
- Timeout: 300 seconds
- Workspace: temporary synthetic Git repository
- Verification: independent black-box cases expecting `42\n`
- Paid fallback: none
- Automatic model/provider switching: none

## Command

```sh
cd /home/gera/delegraft
.venv/bin/python scripts/protected_e2e.py \
  --live --confirm-live \
  --model opencode/deepseek-v4.1-flash-free \
  --identity "$HOME/.local/share/delegraft-identity" \
  --allow opencode.ai:443 \
  --timeout 300
```

## Result

- Task ID: `d27d21942695404db37b03abbb8e01a5`
- Final state: `accepted`
- Verification exit: `0`
- Diff:

```diff
diff --git a/main.py b/main.py
index 3e978a7..517b47d 100644
--- a/main.py
+++ b/main.py
@@ -1 +1 @@
-print(0)
+print(42)
```

- Acceptance/apply digest:
  `9bc0078ca90de7ff93e3c8b720e3d981a68c74cc636f63a7a0136b7f3a8923e0`
- Apply result: `applied: 9bc0078ca90de7ff93e3c8b720e3d981a68c74cc636f63a7a0136b7f3a8923e0`
- Applied file: `print(42)`
- Rollback result: `reversed: 9bc0078ca90de7ff93e3c8b720e3d981a68c74cc636f63a7a0136b7f3a8923e0`
- Rolled-back file: `print(0)`
- Worker and bridge processes after run: none observed
- Delegraft cgroups after run: none observed
- Main OpenCode service: unchanged, still PID 57607 on `127.0.0.1:49374`
- Identity auth after run: `OpenCode Personal stored`

No credentials, authorization headers, auth DB contents or raw provider messages
are included.

## Usage observations

Last step:

- input: 159
- output: 16
- reasoning: 0
- cache read: 6528
- cache write: 0
- provider-reported cost: 0

Observed aggregate (sum of observed steps; not an authoritative total):

- input: 3916
- output: 138
- reasoning: 7
- cache read: 15872
- cache write: 0
- provider-reported cost: 0

Unknown:

- estimated cost
- subscription/quota usage

The aggregate is `observed_complete=true` for the observed fields, but its
semantics remain provider/CLI-dependent; do not present it as a complete billing
total. The run may include internal title/step/retry requests; the harness does
not strictly bound their count.

## Evidence limitations

- Attempt ID and external session ID were not emitted by the harness output for
  this run. The task ID, diff, digest, verification, apply/rollback and cleanup
  evidence are recorded.
- Broker connection counts were not logged by the harness. The worker ran in a
  bubblewrap network namespace with only the loopback bridge to the Unix broker;
  the real provider response and deterministic network tests establish the path,
  but no packet-level broker log is claimed.
- The source repository was synthetic and temporary. The script's normal flow is
  worktree-only until apply; a future harness revision should print the pre-apply
  source state explicitly.

## Security outcome

The run exercised the real provider through the protected path. It does not
prove credential isolation: the separate identity auth database is mounted for
OpenCode and remains worker-readable. HTTPS CONNECT is opaque; the allowlist
does not inspect TLS content. See `SECURITY_BOUNDARIES.md` and
`CODEX_REVIEW.md`.
