from typing import Literal, Self

from pydantic import BaseModel, model_validator

from core.policy import Level  # noqa: TC001  (pydantic evaluates field types)
from core.work import StepKind  # noqa: TC001

REQUIRED_TASK_TYPES = frozenset({"build", "cleanup"})


class TaskTypeSpec(BaseModel):
    """One kind of Task an app works: its Steps and what it delivers."""

    steps: list[StepKind]
    deliverable: str
    verification_cost: Literal["low", "medium", "high"]
    on_failure: Literal["retry_once_then_block"]


class Consumed(BaseModel):
    """The Tools and channels an app consumes."""

    tools: list[str]
    channels: list[str]


class Capabilities(BaseModel):
    """What an app consumes from Core."""

    consumed: Consumed


class Manifest(BaseModel):
    """An app's contract with Core (specification §6)."""

    name: str
    subject: str
    manager: str
    project_steps: list[Literal["plan"]]
    task_types: dict[str, TaskTypeSpec]
    gates: list[str]
    policy_defaults: dict[str, Level]
    capabilities: Capabilities

    @model_validator(mode="after")
    def _check(self) -> Self:
        if set(self.policy_defaults) != set(self.gates):
            msg = "policy_defaults must name exactly the gates"
            raise ValueError(msg)
        missing = REQUIRED_TASK_TYPES - set(self.task_types)
        if missing:
            msg = f"task_types lacks required types: {', '.join(sorted(missing))}"
            raise ValueError(msg)
        return self
