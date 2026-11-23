"""Reactions to Policy and the owner deciding the Manager's gated Requests."""

from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow, payload_of
from core.route import (
    Request,
    RequestAllowed,
    RequestApproved,
    RequestDeclined,
    RequestHeld,
)
from core.tools.github import PrMergeRequested
from core.work import (
    ProjectAbandonRequested,
    ProjectPlanChangeRequested,
    ProjectRow,
    StepRow,
    TaskAbandonRequested,
    TaskPlanAcceptRequested,
    TaskRow,
)
from development.manager import schedule
from development.manager.notes import (
    info_note,
    pr_note,
    project_plan_note,
    task_plan_note,
)
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.inbox import NoteRaiseRequested
    from development.manager.manager import Manager

type TaskGated = TaskPlanAcceptRequested | PrMergeRequested


def _request(db: Session, request_id: int) -> tuple[FactRow, Request]:
    row = db.get_one(FactRow, request_id)
    request = payload_of(row)
    if not isinstance(request, Request):
        msg = f"Fact {request_id} is a {row.type}, not a Request"
        raise TypeError(msg)
    return row, request


def _task_gated(request: Request) -> TaskGated:
    if not isinstance(request, TaskPlanAcceptRequested | PrMergeRequested):
        msg = f"{type(request).__name__} is not held at a Task gate"
        raise TypeError(msg)
    return request


def _review_note(db: Session, request_id: int, request: Request) -> NoteRaiseRequested:
    match request:
        case ProjectPlanChangeRequested():
            project = db.get_one(ProjectRow, request.project_id)
            tasks = list(
                db.scalars(select(TaskRow).where(TaskRow.project_id == project.id))
            )
            return project_plan_note(project, tasks, request_id, request)
        case TaskPlanAcceptRequested():
            task = db.get_one(TaskRow, request.task_id)
            return task_plan_note(task, request_id, request)
        case PrMergeRequested():
            task = db.get_one(TaskRow, request.task_id)
            return pr_note(task, request_id, request)
        case _:
            msg = f"no Review Note for {type(request).__name__}"
            raise TypeError(msg)


def request_held(
    manager: Manager, db: Session, _fact: FactRow, held: RequestHeld
) -> None:
    """Raise the gate's Review Note; a Task gate also blocks the Task on the owner.

    Ignored once the gated Step's Task is closed or its Project inactive: the
    Manager can read this Fact after the owner abandoned them.
    """
    row, request = _request(db, held.request_id)
    if not schedule.step_is_live(db, db.get_one(StepRow, row.step_id)):
        return
    manager.note(db, _review_note(db, held.request_id, request))
    if isinstance(request, ProjectPlanChangeRequested):
        return
    task = db.get_one(TaskRow, _task_gated(request).task_id)
    manager.block(db, task, f"awaiting approval: {held.gate}")


def _reported_note(db: Session, request: Request, gate: str) -> NoteRaiseRequested:
    footer = f"\n\nDone without asking: `{gate}` is at act and report."
    if isinstance(request, ProjectPlanChangeRequested):
        project = db.get_one(ProjectRow, request.project_id)
        return info_note(
            f"Plan changed: {project.title}",
            request.summary + footer,
            project_id=project.id,
        )
    gated = _task_gated(request)
    task = db.get_one(TaskRow, gated.task_id)
    title = (
        f"Task plan accepted: {task.title}"
        if isinstance(gated, TaskPlanAcceptRequested)
        else f"Merging: {task.title}"
    )
    return info_note(
        title, gated.summary + footer, project_id=task.project_id, task_id=task.id
    )


def request_allowed(
    manager: Manager, db: Session, _fact: FactRow, allowed: RequestAllowed
) -> None:
    """Tell the owner a gate at `act_and_report` let a Request through."""
    if allowed.level != "act_and_report" or allowed.gate is None:
        return
    _, request = _request(db, allowed.request_id)
    manager.note(db, _reported_note(db, request, allowed.gate))


def request_approved(
    manager: Manager, db: Session, _fact: FactRow, approved: RequestApproved
) -> None:
    """Unblock a Task held at its gate, if the approval left it blocked.

    An approved merge has already completed the Task by now, so it stays done.
    """
    _, request = _request(db, approved.request_id)
    if isinstance(request, ProjectPlanChangeRequested):
        return
    manager.unblock_if_blocked(db, _task_gated(request).task_id)


def _request_changes(
    manager: Manager, db: Session, row: FactRow, request: Request, feedback: str
) -> None:
    """Rerun the work the owner wants changed, with the owner's feedback.

    Changes to a PR go to an execute Step; changes to a plan rerun its plan Step,
    keeping that Step's input.
    """
    if isinstance(request, PrMergeRequested):
        task = db.get_one(TaskRow, request.task_id)
        manager.unblock_if_blocked(db, task.id)
        manager.start_step(
            db, "execute", task.project_id, task.id, StepInput(feedback=feedback)
        )
        return
    held = db.get_one(StepRow, row.step_id)
    if held.task_id is not None:
        manager.unblock_if_blocked(db, held.task_id)
    inp = StepInput.from_json(held.input).model_copy(update={"feedback": feedback})
    manager.rerun_step(db, held, inp)


def request_declined(
    manager: Manager, db: Session, _fact: FactRow, declined: RequestDeclined
) -> None:
    """Act on the owner's other responses to a Review Note."""
    row, request = _request(db, declined.request_id)
    match declined.response:
        case "request_changes":
            if declined.text is None:
                msg = f"request_changes on Request {row.id} has no text"
                raise ValueError(msg)
            _request_changes(manager, db, row, request, declined.text)
        case "decline":
            return
        case "abandon_task":
            gated = _task_gated(request)
            task = db.get_one(TaskRow, gated.task_id)
            manager.submit(
                db,
                TaskAbandonRequested(
                    task_id=task.id,
                    reason=f"Owner abandoned the Task at {gated.gate()}",
                ),
                project_id=task.project_id,
                task_id=task.id,
            )
        case "abandon_project":
            if row.project_id is None:
                msg = f"Request {row.id} names no Project"
                raise ValueError(msg)
            manager.submit(
                db,
                ProjectAbandonRequested(
                    project_id=row.project_id, reason="Owner abandoned the Project"
                ),
                project_id=row.project_id,
            )
        case response:
            msg = f"unknown response {response!r} to Request {row.id}"
            raise ValueError(msg)
