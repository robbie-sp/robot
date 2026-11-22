import re
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.route import Request
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

NEW_REFERENCE = re.compile(r"new:(\d+)")


class CreateOp(BaseModel):
    """Create a build Task.

    `after` is a Task id, `"new:<i>"` (an earlier create op, by index) or None
    (just before the cleanup Task).
    """

    model_config = ConfigDict(frozen=True)

    op: Literal["create"]
    title: str
    description: str
    after: int | str | None


class EditOp(BaseModel):
    """Edit a Ready Task; a None field is left as it is."""

    model_config = ConfigDict(frozen=True)

    op: Literal["edit"]
    task_id: int
    title: str | None
    description: str | None


class MoveOp(BaseModel):
    """Move a Ready Task to just after another Task; None means first."""

    model_config = ConfigDict(frozen=True)

    op: Literal["move"]
    task_id: int
    after: int | None


class AbandonOp(BaseModel):
    """Abandon a Ready Task."""

    model_config = ConfigDict(frozen=True)

    op: Literal["abandon"]
    task_id: int
    reason: str


type PlanOp = Annotated[
    CreateOp | EditOp | MoveOp | AbandonOp, Field(discriminator="op")
]


class ProjectRevision(BaseModel):
    """A revised Project title and goal."""

    model_config = ConfigDict(frozen=True)

    title: str
    goal: str


class PlanChange(BaseModel):
    """What a Project plan Step proposes: a revision and ordered Task ops."""

    model_config = ConfigDict(frozen=True)

    project: ProjectRevision | None = None
    ops: list[PlanOp] = Field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        """Whether the change revises nothing and has no ops."""
        return self.project is None and not self.ops


class ProjectPlanChangeRequested(Request):
    """Apply a Project plan Step's change, held at `change_project_plan`."""

    project_id: int
    step_id: int
    change: PlanChange
    summary: str
    breakdown: bool

    def gate(self) -> str:
        """Return the gate this Request is held at."""
        return "change_project_plan"


def _task_errors(db: Session, project_id: int, task_id: int, index: int) -> list[str]:
    task = db.get(TaskRow, task_id)
    if task is None or task.project_id != project_id:
        return [f"op {index}: task {task_id} is not a task of project {project_id}"]
    if task.task_type == "cleanup":
        return [f"op {index}: task {task_id} is the cleanup task"]
    if task.state != "ready":
        return [f"op {index}: task {task_id} is {task.state}, not ready"]
    return []


def _after_errors(
    db: Session, project_id: int, after: int | None, index: int, *, own_id: int | None
) -> list[str]:
    if after is None:
        return []
    task = db.get(TaskRow, after)
    if task is None or task.project_id != project_id:
        return [f"op {index}: after {after} is not a task of project {project_id}"]
    if task.task_type == "cleanup":
        return [f"op {index}: nothing may come after the cleanup task"]
    if after == own_id:
        return [f"op {index}: task {after} cannot be moved after itself"]
    return []


def _create_after_errors(
    db: Session, project_id: int, change: PlanChange, op: CreateOp, index: int
) -> list[str]:
    match op.after:
        case None:
            return []
        case int():
            return _after_errors(db, project_id, op.after, index, own_id=None)
        case str() if reference := NEW_REFERENCE.fullmatch(op.after):
            target = int(reference[1])
            if target < index and isinstance(change.ops[target], CreateOp):
                return []
            return [f"op {index}: {op.after} is not an earlier create op"]
        case _:
            return [f"op {index}: after {op.after!r} is not a task id or new:<i>"]


def plan_change_errors(db: Session, project_id: int, change: PlanChange) -> list[str]:
    """List why `change` may not be applied; empty when it may.

    Ops may touch only Ready Tasks of the Project, never the cleanup Task, and
    every `after` must name a Task of the Project (other than the cleanup Task)
    or an earlier create op.
    """
    errors: list[str] = []
    for index, op in enumerate(change.ops):
        match op:
            case CreateOp():
                errors += _create_after_errors(db, project_id, change, op, index)
            case EditOp() | AbandonOp():
                errors += _task_errors(db, project_id, op.task_id, index)
            case MoveOp():
                task_errors = _task_errors(db, project_id, op.task_id, index)
                errors += task_errors or _after_errors(
                    db, project_id, op.after, index, own_id=op.task_id
                )
    return errors
