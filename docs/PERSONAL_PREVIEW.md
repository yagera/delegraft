# Personal Developer Preview acceptance

The preview is not ready until all of these are demonstrated:

- Codex connection without unintended global changes, with explicit per-project consent.
- A live repair that resumes the intended worker session, re-verifies and reviews.
- Explicit application of accepted changes with base, integrity, conflict and dirty-tree checks; a safe rollback procedure.
- Reliable cancellation, recovery without automatic replay, and controlled ownership.
- Independent verification protected from modification by the worker.
- Basic protection against secret disclosure in events, storage, logs and outputs.
- Clear installation, commands and limitations.

Trusted Local is not a sandbox and does not satisfy protected-profile requirements. Preview readiness is not v0.1.0 readiness. Regular dogfooding additionally requires mitigation of critical verifier, process and secret risks. A stable public release requires the full security hardening and independent audit in THREAT_MODEL.md.
