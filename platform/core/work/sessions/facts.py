from pydantic import JsonValue  # noqa: TC002

from core.history import FactPayload


class SessionStarted(FactPayload):
    """A Session began on a Step; its id is the id of this Fact.

    `run_id` names the Session's artifacts directory, which is never keyed by
    the Fact id.
    """

    step_id: int
    run_id: str


class SessionEnded(FactPayload):
    """A Session ended with an outcome."""

    session_id: int
    outcome: dict[str, JsonValue]
    tokens: int | None
    cost_usd: float | None


class SessionFailed(FactPayload):
    """A Session failed."""

    session_id: int
    error: str
    tokens: int | None
    cost_usd: float | None


class SessionInterrupted(FactPayload):
    """A restart interrupted a Session."""

    session_id: int
