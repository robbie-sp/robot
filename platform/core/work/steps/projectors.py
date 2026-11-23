from typing import TYPE_CHECKING

from core.history import FactRow, register_projector
from core.route import (
    RequestApproved,
    RequestDeclined,
    RequestHeld,
    RequestWithdrawn,
)
from core.work.projects.models import ProjectRow, touch_activity
from core.work.steps.facts import (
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


def _step_done(db: Session, row: FactRow, payload: StepDone) -> None:
    step = _step(db, row, payload.step_id, "done")
    step.result = payload.result
    if step.task_id is None:
        db.get_one(ProjectRow, step.project_id).consecutive_failures = 0
        return
    task = db.get_one(TaskRow, step.task_id)
    task.consecutive_failures = 0
    # Only a done validate has a verdict; needs_input and failed outcomes have none.
    if step.kind == "validate" and payload.result["status"] == "done":
        match payload.result["verdict"]:
            case "fail":
                task.validate_failures += 1
            case "pass":
                task.validate_failures = 0
            case verdict:
                msg = f"unknown validate verdict: {verdict!r}"
                raise ValueError(msg)


def _step_failed(db: Session, row: FactRow, payload: StepFailed) -> None:
    step = _step(db, row, payload.step_id, "failed")
    if step.task_id is None:
        db.get_one(ProjectRow, step.project_id).consecutive_failures += 1
    else:
        db.get_one(TaskRow, step.task_id).consecutive_failures += 1


def _step_interrupted(db: Session, row: FactRow, payload: StepInterrupted) -> None:
    _step(db, row, payload.step_id, "interrupted")


def _held(db: Session, row: FactRow, _payload: RequestHeld) -> None:
    if row.step_id is not None:
        _step(db, row, row.step_id, "held")


def _decided(
    db: Session,
    row: FactRow,
    _payload: RequestApproved | RequestDeclined | RequestWithdrawn,
) -> None:
    if row.step_id is not None:
        _step(db, row, row.step_id, "done")


register_projector(StepCreated, _step_created)
register_projector(StepActivated, _step_activated)
register_projector(StepDone, _step_done)
register_projector(StepFailed, _step_failed)
register_projector(StepInterrupted, _step_interrupted)
register_projector(RequestHeld, _held)
register_projector(RequestApproved, _decided)
register_projector(RequestDeclined, _decided)
register_projector(RequestWithdrawn, _decided)
