# Compatibility

Python 3.12+ is targeted. Local observations: Codex 0.171.0 and OpenCode 2.4.4. The installed OpenCode run help exposes JSON output and session selection; flags and output must be rechecked across versions. ACP and server API are future transport candidates. See https://opencode.ai/docs/cli/ and https://git-scm.com/docs/git-worktree.

OpenCode 2.4.4 local help advertises --standalone and --session. Current official OpenCode V2 documentation describes an ordered permissions format and a shared background server by default; neither permission enforcement nor standalone termination has been validated by Delegraft. Documentation may not match the installed build. A local bubblewrap user-namespace probe succeeded, but client authentication and agent tool containment remain untested. See https://opencode.ai/docs/permissions/ and https://opencode.ai/docs/cli/.

MCP Python SDK 1.30.0 supports the experimental stdio server and client handshake. Codex 0.171.0 discovered its tools using temporary CLI configuration; a call was denied under the observed noninteractive approval policy. OpenCode --version runs under bubblewrap with empty HOME and unshared networking; this does not establish authenticated execution or a safe agent sandbox.
