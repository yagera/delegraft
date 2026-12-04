"""Client-independent task lifecycle and adapter contracts."""
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import AsyncIterator, Protocol


class State(StrEnum):
    CREATED = "created"
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    VERIFICATION_PENDING = "verification_pending"
    VERIFYING = "verifying"
    REVIEW_PENDING = "review_pending"
    CHANGES_REQUESTED = "changes_requested"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    INTERRUPTED = "interrupted"


TRANSITIONS = {
    State.CREATED: {State.QUEUED, State.CANCELLED},
    State.QUEUED: {State.RUNNING, State.CANCELLED, State.INTERRUPTED},
    State.RUNNING: {State.WAITING_FOR_APPROVAL, State.VERIFICATION_PENDING, State.FAILED, State.CANCELLED, State.TIMED_OUT, State.INTERRUPTED},
    State.WAITING_FOR_APPROVAL: {State.RUNNING, State.CANCELLED, State.INTERRUPTED, State.FAILED, State.TIMED_OUT},
    State.VERIFICATION_PENDING: {State.VERIFYING, State.CANCELLED},
    State.VERIFYING: {State.REVIEW_PENDING, State.FAILED, State.CANCELLED, State.INTERRUPTED},
    State.REVIEW_PENDING: {State.ACCEPTED, State.REJECTED, State.CHANGES_REQUESTED},
    State.CHANGES_REQUESTED: {State.QUEUED, State.REJECTED, State.CANCELLED},
    State.INTERRUPTED: {State.QUEUED, State.CANCELLED, State.REJECTED},
    State.FAILED: {State.QUEUED},
}


def transition(current: State, target: State) -> State:
    if target not in TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid transition: {current} -> {target}")
    return target


@dataclass(frozen=True)
class Capabilities:
    streaming: bool = False
    continuation: bool = False
    cancellation: bool = False


@dataclass(frozen=True)
class ExecutionRequest:
    task_id: str
    attempt_id: str
    prompt: str
    workspace: Path
    model: str
    session_id: str | None = None


@dataclass(frozen=True)
class AgentEvent:
    kind: str
    raw: dict


class ProviderRateLimited(Exception):
    """The provider reported a limit; retry is always explicit."""


class UnsupportedCapability(Exception):
    """The selected adapter cannot perform the requested operation."""


class AgentAdapter(Protocol):
    def capabilities(self) -> Capabilities: ...
    def run(self, request: ExecutionRequest) -> AsyncIterator[AgentEvent]: ...
