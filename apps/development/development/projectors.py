"""Projectors writing Development's tables from Core's Facts.

Importing this module registers them. Each acts only on the Development app's
Projects and Tasks.
"""

from typing import TYPE_CHECKING, cast

from core.history import FactRow, register_projector
from core.sources import ItemArrived
from core.tools.github import PrClosed, PrMerged, PrMergeRequested
from core.work import (
    ProjectCreated,
    StepAccepted,
    StepDone,
    StepRow,
    TaskActivated,
    TaskCreated,
    TaskRow,
)
from development.models import DevProjectRow, DevProjectSubject, DevTaskRow
from development.slug import slugify

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

APP = "development"


def _dev_task(db: Session, task_id: int) -> DevTaskRow | None:
    """Return the Task's Development row; None if the Task is another app's."""
    if db.get_one(TaskRow, task_id).app != APP:
        return None
    return db.get_one(DevTaskRow, task_id)


def _dev_task_of(row: FactRow) -> int | None:
    """Return the Development Task a Fact is about; None if it is about none.

    For the GitHub Tool's Facts, which take their context from the Request.
    """
    if row.app != APP:
        return None
    return row.task_id


def _project_created(db: Session, row: FactRow, payload: ProjectCreated) -> None:
    """Record the Project's subject; an invalid one raises, rejecting the Project."""
    if row.app != APP:
        return
    subject = DevProjectSubject.model_validate(payload.subject)
    db.add(DevProjectRow(project_id=payload.project_id, **subject.model_dump()))


def _task_created(db: Session, row: FactRow, _payload: TaskCreated) -> None:
    if db.get_one(TaskRow, row.id).app != APP:
        return
    db.add(
        DevTaskRow(
            task_id=row.id,
            branch=None,
            pr_number=None,
            pr_url=None,
            pr_state=None,
            plan_commit=None,
            validate_failures=0,
        )
    )


def _task_activated(db: Session, _row: FactRow, payload: TaskActivated) -> None:
    """Name the Task's branch: `dev/<slug>/<position>-<slug of title or task-id>`."""
    if (dev_task := _dev_task(db, payload.task_id)) is None:
        return
    task = db.get_one(TaskRow, payload.task_id)
    # A Development Task belongs to a Project.
    slug = db.get_one(DevProjectRow, cast("int", task.project_id)).slug
    dev_task.branch = (
        f"dev/{slug}/{task.position}-{slugify(task.title, f'task-{task.id}')}"
    )


def _step_accepted(db: Session, _row: FactRow, payload: StepAccepted) -> None:
    """Record the accepted Task plan's commit; validate rounds start again."""
    step = db.get_one(StepRow, payload.step_id)
    if step.task_id is None or (task := _dev_task(db, step.task_id)) is None:
        return
    if step.result is None:
        msg = f"accepted Step {step.id} has no result"
        raise ValueError(msg)
    task.plan_commit = cast("str", step.result["commit_sha"])
    task.validate_failures = 0


def _step_done(db: Session, _row: FactRow, payload: StepDone) -> None:
    """Record an execute's PR, once `parse_outcome` checked it; count verdicts.

    A failed verdict adds one to the count; a pass resets it.
    """
    step = db.get_one(StepRow, payload.step_id)
    if step.task_id is None or (task := _dev_task(db, step.task_id)) is None:
        return
    if step.kind == "execute" and payload.result.get("pr_url") is not None:
        task.pr_number = cast("int", payload.result["pr_number"])
        task.pr_url = cast("str", payload.result["pr_url"])
        task.pr_state = "open"
        return
    if step.kind != "validate" or payload.result["status"] != "done":
        return
    match payload.result["verdict"]:
        case "fail":
            task.validate_failures += 1
        case "pass":
            task.validate_failures = 0
        case verdict:
            msg = f"unknown validate verdict: {verdict!r}"
            raise ValueError(msg)


def _pr_merge_requested(db: Session, row: FactRow, _payload: PrMergeRequested) -> None:
    if (task_id := _dev_task_of(row)) is not None:
        db.get_one(DevTaskRow, task_id).validate_failures = 0


def _item_arrived(db: Session, row: FactRow, payload: ItemArrived) -> None:
    """Follow the PR's state on GitHub: merged or closed there."""
    if payload.kind not in {"pr_merged", "pr_closed"}:
        return
    if (task_id := _dev_task_of(row)) is not None:
        task = db.get_one(DevTaskRow, task_id)
        task.pr_state = "merged" if payload.kind == "pr_merged" else "closed"


def _pr_merged(db: Session, row: FactRow, _payload: PrMerged) -> None:
    if (task_id := _dev_task_of(row)) is not None:
        db.get_one(DevTaskRow, task_id).pr_state = "merged"


def _pr_closed(db: Session, row: FactRow, _payload: PrClosed) -> None:
    if (task_id := _dev_task_of(row)) is not None:
        db.get_one(DevTaskRow, task_id).pr_state = "closed"


register_projector(ProjectCreated, _project_created)
register_projector(TaskCreated, _task_created)
register_projector(TaskActivated, _task_activated)
register_projector(StepAccepted, _step_accepted)
register_projector(StepDone, _step_done)
register_projector(PrMergeRequested, _pr_merge_requested)
register_projector(ItemArrived, _item_arrived)
register_projector(PrMerged, _pr_merged)
register_projector(PrClosed, _pr_closed)
