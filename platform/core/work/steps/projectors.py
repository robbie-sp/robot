from typing import TYPE_CHECKING, cast

from sqlalchemy import select

from core.history import FactRow, register_projector
from core.route import (
    RequestApproved,
    RequestDeclined,
    RequestHeld,
    RequestWithdrawn,
)
from core.work.projects.models import ProjectRow, touch_activity
from core.work.steps.facts import (
    StepAccepted,
    StepActivated,
    StepCreated,
    StepDone,
    StepFailed,
    StepInterrupted,
)
from core.work.steps.models import StepRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _step(db: Session, row: FactRow, step_id: int, state: str) -> StepRow:
    step = db.get_one(StepRow, step_id)
    step.state = state
    touch_activity(db, step.project_id, row.at)
    return step


def _step_created(db: Session, row: FactRow, payload: StepCreated) -> None:
    db.add(
        StepRow(
            id=payload.step_id,
            app=payload.app,
            project_id=payload.project_id,
            task_id=payload.task_id,
            kind=payload.kind,
            state="pending",
            input=payload.input,
            result=None,
        )
    )
    touch_activity(db, payload.project_id, row.at)


def _step_activated(db: Session, row: FactRow, payload: StepActivated) -> None:
    _step(db, row, payload.step_id, "active")


def _failure_count_owner(db: Session, step: StepRow) -> ProjectRow | TaskRow:
    """Return what counts the Step's failures: its Task, else its Project."""
    if step.task_id is not None:
        return db.get_one(TaskRow, step.task_id)
    # `StepStartRequested` guarantees a Step without a Task has a Project.
    return db.get_one(ProjectRow, cast("int", step.project_id))


def _step_done(db: Session, row: FactRow, payload: StepDone) -> None:
    """Store the result, which only the Step's app interprets."""
    step = _step(db, row, payload.step_id, "done")
    step.result = payload.result
    _failure_count_owner(db, step).consecutive_failures = 0


def _step_failed(db: Session, row: FactRow, payload: StepFailed) -> None:
    step = _step(db, row, payload.step_id, "failed")
    _failure_count_owner(db, step).consecutive_failures += 1


def _step_accepted(db: Session, row: FactRow, payload: StepAccepted) -> None:
    touch_activity(db, db.get_one(StepRow, payload.step_id).project_id, row.at)


def _step_interrupted(db: Session, row: FactRow, payload: StepInterrupted) -> None:
    _step(db, row, payload.step_id, "interrupted")


def _held(db: Session, row: FactRow, payload: RequestHeld) -> None:
    """Hold the Step at a gate; a trust hold leaves its running Session alone."""
    if row.step_id is not None and not payload.below_trust:
        _step(db, row, row.step_id, "held")


def _held_for_trust(db: Session, request_id: int) -> bool:
    """Whether the Request's hold was for trust, which never held its Step."""
    below_trust = db.scalars(
        select(FactRow.payload["below_trust"].as_boolean()).where(
            FactRow.type == "RequestHeld",
            FactRow.payload["request_id"].as_integer() == request_id,
        )
    ).first()
    return bool(below_trust)


def _decided(
    db: Session,
    row: FactRow,
    payload: RequestApproved | RequestDeclined | RequestWithdrawn,
) -> None:
    if row.step_id is not None and not _held_for_trust(db, payload.request_id):
        _step(db, row, row.step_id, "done")


register_projector(StepCreated, _step_created)
register_projector(StepActivated, _step_activated)
register_projector(StepDone, _step_done)
register_projector(StepFailed, _step_failed)
register_projector(StepInterrupted, _step_interrupted)
register_projector(StepAccepted, _step_accepted)
register_projector(RequestHeld, _held)
register_projector(RequestApproved, _decided)
register_projector(RequestDeclined, _decided)
register_projector(RequestWithdrawn, _decided)
