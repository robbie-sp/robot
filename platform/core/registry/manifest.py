from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from core.policy import Level, TrustLevel  # noqa: TC001  (pydantic evaluates types)
from core.triggers.spec import TriggerSpec, spec_errors


class TaskTypeSpec(BaseModel):
    """One kind of Task an app works: its Steps and what it delivers.

    `gates` maps a Step kind to the gate that accepts such a Step's result.
    `stages` are the Steps a Note's header shows, in order; absent, all `steps`.
    """

    model_config = ConfigDict(extra="forbid")

    steps: list[str]
    gates: dict[str, str] = {}
    stages: list[str] | None = None
    deliverable: str
    verification_cost: Literal["low", "medium", "high"]
    on_failure: Literal["retry_once_then_block"]
    trust_threshold: TrustLevel | None = None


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

    `project_gates` maps a Project Step kind to the gate that accepts such a
    Step's result. `tasks_need_project` makes Core refuse a Task with no Project
    from this app.

    `runtime` names the app's `AppRuntime` class as `module:Class`. `triggers` are
    the Triggers the app declares; install makes them rows. `trust_threshold`
    is the app's default threshold, and a Task type may override it; absent, the
    strictest, Internal.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    subject: str
    runtime: str
    front_door: bool = False
    project_steps: list[str]
    project_gates: dict[str, str] = {}
    tasks_need_project: bool = False
    task_types: dict[str, TaskTypeSpec]
    gates: list[str]
    policy_defaults: dict[str, Level]
    capabilities: Capabilities
    triggers: list[TriggerSpec] = []
    trust_threshold: TrustLevel = "internal"

    def _check_project_gates(self) -> None:
        ungated_kinds = sorted(set(self.project_gates) - set(self.project_steps))
        if ungated_kinds:
            msg = f"project_gates kinds not in project_steps: {ungated_kinds}"
            raise ValueError(msg)
        undeclared = sorted(set(self.project_gates.values()) - set(self.gates))
        if undeclared:
            msg = f"project_gates names gates not in gates: {undeclared}"
            raise ValueError(msg)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if set(self.policy_defaults) != set(self.gates):
            msg = "policy_defaults must name exactly the gates"
            raise ValueError(msg)
        self._check_project_gates()
        for name, task_type in self.task_types.items():
            if not task_type.steps:
                msg = f"task type {name} has no steps"
                raise ValueError(msg)
            repeated = sorted(
                {k for k in task_type.steps if task_type.steps.count(k) > 1}
            )
            if repeated:
                msg = f"task type {name} repeats steps: {repeated}"
                raise ValueError(msg)
            unknown_stages = sorted(set(task_type.stages or []) - set(task_type.steps))
            if unknown_stages:
                msg = f"task type {name} stages not in its steps: {unknown_stages}"
                raise ValueError(msg)
            ungated = sorted(set(task_type.gates) - set(task_type.steps))
            if ungated:
                msg = f"task type {name} gates kinds not in its steps: {ungated}"
                raise ValueError(msg)
            undeclared = sorted(set(task_type.gates.values()) - set(self.gates))
            if undeclared:
                msg = f"task type {name} names gates not in gates: {undeclared}"
                raise ValueError(msg)
        names = [trigger.name for trigger in self.triggers]
        repeated_names = sorted({n for n in names if names.count(n) > 1})
        if repeated_names:
            msg = f"triggers repeat names: {repeated_names}"
            raise ValueError(msg)
        errors = [
            error
            for trigger in self.triggers
            for error in spec_errors(trigger, self.task_types)
        ]
        if errors:
            msg = "; ".join(errors)
            raise ValueError(msg)
        return self
