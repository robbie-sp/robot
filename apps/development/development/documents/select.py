"""Choosing which working documents a Step is handed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from development.documents.index import PROJECT_DESIGN, TASK_PLAN, latest
from development.documents.worktree import WorkingDocument

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.work import StepRow, TaskRow


@dataclass(frozen=True)
class Selection:
    """What a Step is handed: the versions to copy, and what has no version.

    `unwritten` lines point the Step at a Task's section in the Project design,
    for a Task planned before documents were versions.
    """

    documents: list[WorkingDocument]
    unwritten: list[str]


def section_heading(task: TaskRow) -> str:
    """Return the heading of a Task's section in a Project design."""
    return f"## Task {task.position}: {task.title}"


def _position(task: TaskRow) -> int:
    """Return a Project Task's position; every Task of a Project has one."""
    return cast("int", task.position)


def _section_pointer(task: TaskRow) -> str:
    return (
        f"- Task {task.position} ({task.title}) has no plan document: read its "
        f"section, headed `{section_heading(task)}`, in the Project design"
    )


def _earlier_plans(
    db: Session, project_id: int, tasks: list[TaskRow], task: TaskRow | None
) -> Selection:
    """Choose the accepted plan of each Task before `task` (every Task if None)."""
    chosen: list[WorkingDocument] = []
    unwritten: list[str] = []
    design = latest(db, project_id, None, PROJECT_DESIGN, "accepted")
    for other in tasks:
        if task is not None and _position(other) >= _position(task):
            continue
        plan = latest(db, project_id, other.id, TASK_PLAN, "accepted")
        if plan is not None:
            label = (
                f"Task {other.position} plan: {other.title} (accepted, v{plan.version})"
            )
            chosen.append(WorkingDocument(label, plan, f"task-{other.position}-plan"))
        elif other.state == "done" and design is not None:
            unwritten.append(_section_pointer(other))
    return Selection(chosen, unwritten)


def _own_plan(
    db: Session, step: StepRow, project_id: int, task: TaskRow, *, has_design: bool
) -> Selection:
    """Choose the Task's own plan: the staged one for its plan Step, else accepted."""
    name = f"task-{task.position}-plan"
    if step.kind == "plan":
        staged = latest(db, project_id, task.id, TASK_PLAN, "staged")
        if staged is None:
            return Selection([], [])
        label = f"This Task's plan under review (staged, v{staged.version})"
        return Selection([WorkingDocument(label, staged, name)], [])
    own = latest(db, project_id, task.id, TASK_PLAN, "accepted")
    if own is not None:
        label = f"This Task's plan (accepted, v{own.version})"
        return Selection([WorkingDocument(label, own, name)], [])
    if task.task_type == "build" and has_design:
        return Selection([], [_section_pointer(task)])
    return Selection([], [])


def select_for_step(
    db: Session, step: StepRow, tasks: list[TaskRow], task: TaskRow | None
) -> Selection:
    """Choose the working documents `step` may read.

    Every Step gets the accepted Project design and the accepted plan of each
    earlier Task. A Task's plan Step also gets its latest staged plan, to
    revise on feedback; its other Steps get its own accepted plan.
    """
    project_id = cast("int", step.project_id)
    design = latest(db, project_id, None, PROJECT_DESIGN, "accepted")
    parts = [_earlier_plans(db, project_id, tasks, task)]
    if task is not None:
        parts.append(
            _own_plan(db, step, project_id, task, has_design=design is not None)
        )
    chosen = (
        []
        if design is None
        else [
            WorkingDocument(
                f"Project design (accepted, v{design.version})", design, PROJECT_DESIGN
            )
        ]
    )
    for part in parts:
        chosen.extend(part.documents)
    return Selection(chosen, [line for part in parts for line in part.unwritten])
