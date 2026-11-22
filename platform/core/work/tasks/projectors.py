from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow, register_projector
from core.work.projects.models import ProjectRow, touch_activity
from core.work.tasks.facts import (
    TaskAbandoned,
    TaskActivated,
    TaskBlocked,
    TaskCompleted,
    TaskCreated,
    TaskEdited,
    TaskMoved,
    TaskPlanAccepted,
    TaskPrRecorded,
    TaskUnblocked,
)
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _task(db: Session, row: FactRow, task_id: int) -> TaskRow:
    task = db.get_one(TaskRow, task_id)
    touch_activity(db, task.project_id, row.at)
    return task


def _task_created(db: Session, row: FactRow, payload: TaskCreated) -> None:
    project = db.get_one(ProjectRow, payload.project_id)
    for later in db.scalars(
        select(TaskRow).where(
            TaskRow.project_id == payload.project_id,
            TaskRow.position >= payload.position,
        )
    ):
        later.position += 1
    db.add(
        TaskRow(
            id=row.id,
            project_id=payload.project_id,
            app=project.app,
            task_type=payload.task_type,
            position=payload.position,
            title=payload.title,
            description=payload.description,
            state="ready",
            blocked_on=None,
            blocked_reason=None,
            consecutive_failures=0,
            validate_failures=0,
            branch=None,
            pr_number=None,
            pr_url=None,
        )
    )
    touch_activity(db, payload.project_id, row.at)


def _task_edited(db: Session, row: FactRow, payload: TaskEdited) -> None:
    task = _task(db, row, payload.task_id)
    task.title = payload.title
    task.description = payload.description


def _task_moved(db: Session, row: FactRow, payload: TaskMoved) -> None:
    moved = _task(db, row, payload.task_id)
    ordered = list(
        db.scalars(
            select(TaskRow)
            .where(TaskRow.project_id == moved.project_id, TaskRow.id != moved.id)
            .order_by(TaskRow.position)
        )
    )
    index = (
        0
        if payload.after_task_id is None
        else ordered.index(db.get_one(TaskRow, payload.after_task_id)) + 1
    )
    ordered.insert(index, moved)
    for position, task in enumerate(ordered, start=1):
        task.position = position


def _task_abandoned(db: Session, row: FactRow, payload: TaskAbandoned) -> None:
    _task(db, row, payload.task_id).state = "abandoned"


def _task_activated(db: Session, row: FactRow, payload: TaskActivated) -> None:
    task = _task(db, row, payload.task_id)
    task.state = "active"
    task.branch = payload.branch


def _task_blocked(db: Session, row: FactRow, payload: TaskBlocked) -> None:
    task = _task(db, row, payload.task_id)
    task.state = "blocked"
    task.blocked_on = payload.blocked_on
    task.blocked_reason = payload.reason


def _task_unblocked(db: Session, row: FactRow, payload: TaskUnblocked) -> None:
    task = _task(db, row, payload.task_id)
    task.state = "active"
    task.blocked_on = None
    task.blocked_reason = None


def _task_plan_accepted(db: Session, row: FactRow, payload: TaskPlanAccepted) -> None:
    _task(db, row, payload.task_id).validate_failures = 0


def _task_pr_recorded(db: Session, row: FactRow, payload: TaskPrRecorded) -> None:
    task = _task(db, row, payload.task_id)
    task.pr_number = payload.pr_number
    task.pr_url = payload.pr_url


def _task_completed(db: Session, row: FactRow, payload: TaskCompleted) -> None:
    _task(db, row, payload.task_id).state = "done"


register_projector(TaskCreated, _task_created)
register_projector(TaskEdited, _task_edited)
register_projector(TaskMoved, _task_moved)
register_projector(TaskAbandoned, _task_abandoned)
register_projector(TaskActivated, _task_activated)
register_projector(TaskBlocked, _task_blocked)
register_projector(TaskUnblocked, _task_unblocked)
register_projector(TaskPlanAccepted, _task_plan_accepted)
register_projector(TaskPrRecorded, _task_pr_recorded)
register_projector(TaskCompleted, _task_completed)
