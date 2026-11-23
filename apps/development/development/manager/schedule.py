"""The scheduling rule: one Task at a time per Project, in position order."""

from typing import TYPE_CHECKING

from sqlalchemy import and_, or_, select

from core.inbox import NoteRow
from core.work import ProjectRow, StepRow, TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

AWAITING_ANSWER_KINDS = ("steer", "decide")
CLOSED_TASK_STATES = ("done", "abandoned")


def project_busy(db: Session, project_id: int) -> bool:
    """Whether the Project's next Task must wait.

    True while any Step of the Project is pending or active, a Project Step is
    held, a Task is active or blocked, or a Project Step awaits the owner's
    answer (an open steer or decide Note with no Task). Steps of done or
    abandoned Tasks don't count: the runner never starts them.
    """
    step = db.scalars(
        select(StepRow.id)
        .outerjoin(TaskRow, TaskRow.id == StepRow.task_id)
        .where(
            StepRow.project_id == project_id,
            or_(TaskRow.id.is_(None), TaskRow.state.not_in(CLOSED_TASK_STATES)),
            or_(
                StepRow.state.in_(("pending", "active")),
                and_(StepRow.task_id.is_(None), StepRow.state == "held"),
            ),
        )
    ).first()
    task = db.scalars(
        select(TaskRow.id).where(
            TaskRow.project_id == project_id,
            TaskRow.state.in_(("active", "blocked")),
        )
    ).first()
    awaiting = db.scalars(
        select(NoteRow.id).where(
            NoteRow.project_id == project_id,
            NoteRow.task_id.is_(None),
            NoteRow.state == "open",
            NoteRow.kind.in_(AWAITING_ANSWER_KINDS),
        )
    ).first()
    return step is not None or task is not None or awaiting is not None


def next_task(db: Session, project_id: int) -> TaskRow | None:
    """Return the Project's Ready Task with the lowest position, if any."""
    return db.scalars(
        select(TaskRow)
        .where(TaskRow.project_id == project_id, TaskRow.state == "ready")
        .order_by(TaskRow.position)
    ).first()


def ready_tasks_remain(db: Session, project_id: int) -> bool:
    """Whether the Project has any Ready Task (the cleanup Task included)."""
    return next_task(db, project_id) is not None


def no_open_tasks(db: Session, project_id: int) -> bool:
    """Whether every Task of the Project is done or abandoned."""
    open_task = db.scalars(
        select(TaskRow.id).where(
            TaskRow.project_id == project_id,
            TaskRow.state.not_in(CLOSED_TASK_STATES),
        )
    ).first()
    return open_task is None


def step_is_live(db: Session, step: StepRow) -> bool:
    """Whether a Step's result still matters: its Project active, its Task open.

    A Step can end after its Task or Project was abandoned; its result is then
    ignored.
    """
    if db.get_one(ProjectRow, step.project_id).state != "active":
        return False
    return (
        step.task_id is None
        or db.get_one(TaskRow, step.task_id).state not in CLOSED_TASK_STATES
    )
