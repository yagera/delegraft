# Project status

Implemented: initial Python package, lifecycle transition rules, adapter protocol and PATH-based doctor.

Tested: see session report; no live bridge test yet.

Planned: persistence, configuration, OpenCode adapter, MCP, workspace isolation, independent verification, repair, budgets and security enforcement. No release criteria are met merely by this bootstrap. No sandbox has been implemented.

Bootstrap verification: editable installation succeeded with pip build isolation in a fresh project venv; three unittest lifecycle checks passed; doctor detected Codex, OpenCode and Git on PATH. An initial install without build isolation failed because the venv lacked setuptools. No live agent execution or MCP test was run.
