# Preview E2E scenario

Status: deterministic scenario implemented; live mode requires explicit user consent.

## Deterministic scenario

`scripts/e2e_preview.py` creates a synthetic Git repository, starts the MCP stdio server with Trusted Local, uses a local fake OpenCode-compatible executable (no model call), and exercises:

1. submit a task that produces the wrong result;
2. black-box verification fails;
3. review `request_changes`;
4. continue the same recorded session with feedback;
5. verification passes;
6. review `accept`;
7. close the server, preview the accepted patch;
8. apply with the exact SHA-256;
9. reverse the exact patch.

Run:

```sh
.venv/bin/python scripts/e2e_preview.py
```

The script prints a JSON evidence summary. It is a deterministic integration test, not a live model execution or a security proof. `tests/test_e2e_preview.py` runs the same scenario when bubblewrap/cgroup isolation is available.

## Live scenario

Live mode is opt-in and uses the real OpenCode client:

```sh
.venv/bin/python scripts/e2e_preview.py --live --confirm-live \
  --model opencode/deepseek-v4.1-flash-free
```

Before approving, the operator must confirm:

- the free model identifier from the provider registry;
- the number of calls (initial attempt and one bounded repair);
- the exact command, state directory, worktree root and synthetic project;
- the identity/XDG directories and that no user HOME/credential is exposed;
- the network policy and that egress is not yet externally enforced for Trusted Local;
- expected results, verification cases and evidence retention;
- residual risk that Trusted Local has host authority and is not a sandbox.

Do not automatically fall back to a paid model. Do not run live mode on user data. A live run does not make the project Personal Preview ready unless the protected verifier, credential and network criteria are also met.

## Evidence pack

Record:

- commit and branch;
- Python, Codex/OpenCode and bubblewrap versions;
- full command line;
- model identifier;
- test counts and quality-check results;
- sanitized task ID, states, verification exits, apply/rollback digests;
- known limitations and any failed checks.

Never record credentials, raw provider messages or private user paths.
