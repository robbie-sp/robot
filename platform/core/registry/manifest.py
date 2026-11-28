from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from core.policy import Level  # noqa: TC001  (pydantic evaluates field types)


class TaskTypeSpec(BaseModel):
    """One kind of Task an app works: its Steps and what it delivers."""

    model_config = ConfigDict(extra="forbid")

    steps: list[str]
    deliverable: str
    verification_cost: Literal["low", "medium", "high"]
    on_failure: Literal["retry_once_then_block"]


class Consumed(BaseModel):
    """The Tools and channels an app consumes."""

    model_config = ConfigDict(extra="forbid")

    tools: list[str]
    channels: list[str]


class Capabilities(BaseModel):
    """What an app consumes from Core."""

    model_config = ConfigDict(extra="forbid")

    consumed: Consumed


class Manifest(BaseModel):
    """An app's contract with Core (specification §6).

    `runtime` names the app's `AppRuntime` class as `module:Class`.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    subject: str
    runtime: str
    front_door: bool = False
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
        return self
