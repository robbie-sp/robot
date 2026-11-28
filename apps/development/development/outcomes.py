from typing import TYPE_CHECKING, Literal, Self

from pydantic import Field, model_validator

from core.work import PlanChange  # noqa: TC001
from core.work.sessions.app import BaseOutcome

if TYPE_CHECKING:
    from core.work import StepRow


def _require(outcome: BaseOutcome, **fields: object) -> None:
    """Raise unless every named field of a done `outcome` is set."""
    if outcome.status != "done":
        return
    for name, value in fields.items():
        if value is None:
            msg = f"a done outcome requires {name}"
            raise ValueError(msg)


class ProjectPlanOutcome(BaseOutcome):
    """A Project plan Step's outcome: the proposed plan change."""

    plan_change: PlanChange | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, plan_change=self.plan_change)
        return self


class TaskPlanOutcome(BaseOutcome):
    """A Task plan Step's outcome: the pushed commit and the design section."""

    commit_sha: str | None = None
    section_md: str | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, commit_sha=self.commit_sha, section_md=self.section_md)
        return self


class ExecuteOutcome(BaseOutcome):
    """An execute Step's outcome: the open PR.

    `pr_url` is not the agent's to write: `parse_outcome` sets it from GitHub.
    """

    pr_number: int | None = None
    pr_url: str | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, pr_number=self.pr_number)
        return self


class ValidateOutcome(BaseOutcome):
    """A validate Step's outcome: the verdict and its must-fix findings."""

    verdict: Literal["pass", "fail"] | None = None
    findings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, verdict=self.verdict)
        return self


def outcome_model(step: StepRow, task_type: str | None) -> type[BaseOutcome]:
    """Return the outcome model for `step`; `task_type` is None for a Project Step."""
    if step.kind == "plan":
        return ProjectPlanOutcome if task_type is None else TaskPlanOutcome
    if step.kind == "execute":
        return ExecuteOutcome
    return ValidateOutcome
