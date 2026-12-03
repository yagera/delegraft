"""Typed configuration for the initial transport, with fail-closed defaults."""
from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class AgentConfig:
    agent_id: str = 'opencode'
    adapter: str = 'opencode'
    executable: str = 'opencode'
    model: str = 'opencode/deepseek-v4.1-flash-free'
    provider: str = 'opencode'
    role: str = 'worker'
    transport: str = 'cli-jsonl'
    timeout_seconds: int = 300
    max_repair_rounds: int = 3

    def __post_init__(self):
        for field in ('agent_id', 'adapter', 'executable', 'model', 'provider', 'role', 'transport'):
            if not isinstance(getattr(self, field), str) or not getattr(self, field):
                raise ValueError(f'{field} must be a non-empty string')
        if type(self.timeout_seconds) is not int or self.timeout_seconds <= 0:
            raise ValueError('timeout_seconds must be a positive integer')
        if type(self.max_repair_rounds) is not int or not 0 <= self.max_repair_rounds <= 10:
            raise ValueError('max_repair_rounds must be between 0 and 10')


def load_agent(user: Path | None = None, project: Path | None = None,
               overrides: dict | None = None) -> AgentConfig:
    values = {}
    for config_file in (user, project):
        if config_file is not None and config_file.exists():
            with config_file.open('rb') as stream:
                document = tomllib.load(stream)
            if set(document) - {'agent'} or not isinstance(document.get('agent', {}), dict):
                raise ValueError('Only an [agent] table is supported')
            values.update(document.get('agent', {}))
    values.update(overrides or {})
    return AgentConfig(**values)
