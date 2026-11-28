from typing import Self

from pydantic import JsonValue, model_validator

from core.history import FactPayload
from core.route import Request


class StepStartRequested(Request):
    """Start a Step of a kind its app's manifest declares; its id is this Fact's id.

    A Step is of a Task, or of a Project when `task_id` is None; it needs at least
    one of the two. Its app is its Task's, or its Project's.
    """

    kind: str
    project_id: int | None
    task_id: int | None
    input: dict[str, JsonValue]

    @model_validator(mode="after")
    def _names_a_project_or_a_task(self) -> Self:
        if self.project_id is None and self.task_id is None:
            msg = "a Step needs a project_id or a task_id"
            raise ValueError(msg)
        return self


class StepCreated(FactPayload):
    """A pending Step was created."""

    step_id: int
    app: str
    kind: str
    project_id: int | None
    task_id: int | None
    input: dict[str, JsonValue]


class StepAcceptRequested(Request):
    """Accept a done Step's result, at the gate its app's manifest names.

    Core sets `gate_name` from the manifest before routing; a requester's value is
    overwritten.
    """

    step_id: int
    summary: str
    gate_name: str | None = None

    def gate(self) -> str | None:
        """Return the gate this Request is held at."""
        return self.gate_name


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


class StepAccepted(FactPayload):
    """The Step's result was accepted."""

    step_id: int
