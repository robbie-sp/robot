from typing import Literal

from pydantic import JsonValue  # noqa: TC002

from core.history import FactPayload
from core.route import Request

type StepKind = Literal["plan", "execute", "validate"]


class StepStartRequested(Request):
    """Start a Step; its id is the id of this Fact."""

    kind: StepKind
    project_id: int
    task_id: int | None
    input: dict[str, JsonValue]


class StepCreated(FactPayload):
    """A pending Step was created."""

    step_id: int
    kind: StepKind
    project_id: int
    task_id: int | None
    input: dict[str, JsonValue]


class StepActivated(FactPayload):
    """A Session began working the Step."""

    step_id: int


class StepDone(FactPayload):
    """The Step finished with a result."""

    step_id: int
    result: dict[str, JsonValue]


class StepFailed(FactPayload):
    """The Step failed."""

    step_id: int
    error: str


class StepInterrupted(FactPayload):
    """A restart interrupted the Step; it does not count as a failure."""

    step_id: int
