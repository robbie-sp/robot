"""Choosing which working documents a Step is handed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from core.work import StepRow
from development.documents.index import PROJECT_DESIGN, TASK_PLAN, latest
from development.documents.worktree import WorkingDocument

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.work import TaskRow
    from development.models import DevDocumentRow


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


def _noun(db: Session, version: DevDocumentRow) -> str:
    """Return "design" for a version a design Step wrote, else "plan"."""
    if version.step_id is not None:
        written_by = db.get(StepRow, version.step_id)
        if written_by is not None and written_by.kind == "design":
            return "design"
    return "plan"


def _own_plan(
    db: Session, step: StepRow, project_id: int, task: TaskRow, *, has_design: bool
) -> Selection:
    """Choose the Task's own `task_plan` version for `step`.

    A design or plan Step gets its staged version, to revise on feedback; a
    plan Step with none staged gets the accepted design. Other Steps get the
    accepted version. The label says design or plan by the Step that wrote it.
    """
    name = f"task-{task.position}-plan"
    if step.kind in {"design", "plan"}:
        staged = latest(db, project_id, task.id, TASK_PLAN, "staged")
        if staged is not None:
            label = (
                f"This Task's {_noun(db, staged)} under review "
                f"(staged, v{staged.version})"
            )
            return Selection([WorkingDocument(label, staged, name)], [])
        if step.kind == "design":
            return Selection([], [])
    own = latest(db, project_id, task.id, TASK_PLAN, "accepted")
    if own is not None:
        label = f"This Task's {_noun(db, own)} (accepted, v{own.version})"
        return Selection([WorkingDocument(label, own, name)], [])
    if task.task_type == "build" and has_design:
        return Selection([], [_section_pointer(task)])
    return Selection([], [])


def _with_earlier(
    db: Session,
    project_id: int,
    tasks: list[TaskRow],
    task: TaskRow | None,
    first: WorkingDocument,
) -> Selection:
    """Choose `first`, then the accepted plan of each Task before `task`."""
    earlier = _earlier_plans(db, project_id, tasks, task)
    return Selection([first, *earlier.documents], earlier.unwritten)


def select_for_step(
    db: Session, step: StepRow, tasks: list[TaskRow], task: TaskRow | None
) -> Selection:
    """Choose the working documents `step` may read.

    Every Step gets the accepted Project design and the accepted plan of each
    earlier Task. A Task's design and plan Steps also get its latest staged
    version, to revise on feedback; a plan Step with none gets the accepted
    design; its other Steps get its own accepted version. A Project's design
    Step gets the staged design (a captured one, or its own to revise on
    feedback) in place of the accepted one, when there is one.
    """
    project_id = cast("int", step.project_id)
    design = latest(db, project_id, None, PROJECT_DESIGN, "accepted")
    if task is None and step.kind == "design":
        staged = latest(db, project_id, None, PROJECT_DESIGN, "staged")
        if staged is not None:
            label = f"Project design under review (staged, v{staged.version})"
            return _with_earlier(
                db,
                project_id,
                tasks,
                task,
                WorkingDocument(label, staged, PROJECT_DESIGN),
            )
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
