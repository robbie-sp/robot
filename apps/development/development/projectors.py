"""Projectors writing Development's tables from Core's Facts.

Importing this module registers them. Each acts only on the Development app's
Projects and Tasks.
"""

from typing import TYPE_CHECKING

from core.history import FactRow, register_projector
from core.sources import ItemArrived
from core.tools.github import PrMerged, PrMergeRequested
from core.work import (
    ProjectCreated,
    ProjectRow,
    StepDone,
    StepRow,
    TaskActivated,
    TaskCreated,
    TaskPlanAccepted,
    TaskPrRecorded,
    TaskRow,
)
from development.models import DevProjectRow, DevTaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

APP = "development"


def _dev_task(db: Session, task_id: int) -> DevTaskRow | None:
    """Return the Task's Development row; None if the Task is another app's."""
    if db.get_one(TaskRow, task_id).app != APP:
        return None
    return db.get_one(DevTaskRow, task_id)


def _project_created(db: Session, row: FactRow, payload: ProjectCreated) -> None:
    if row.app != APP:
        return
    db.add(
        DevProjectRow(
            project_id=payload.project_id,
            repo=payload.repo,
            base_branch=payload.base_branch,
            slug=payload.slug,
        )
    )


def _task_created(db: Session, row: FactRow, payload: TaskCreated) -> None:
    if db.get_one(ProjectRow, payload.project_id).app != APP:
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
    if (task := _dev_task(db, payload.task_id)) is not None:
        task.branch = payload.branch


def _task_pr_recorded(db: Session, _row: FactRow, payload: TaskPrRecorded) -> None:
    if (task := _dev_task(db, payload.task_id)) is not None:
        task.pr_number = payload.pr_number
        task.pr_url = payload.pr_url
        task.pr_state = "open"


def _task_plan_accepted(db: Session, _row: FactRow, payload: TaskPlanAccepted) -> None:
    if (task := _dev_task(db, payload.task_id)) is not None:
        task.plan_commit = payload.commit_sha


def _step_done(db: Session, _row: FactRow, payload: StepDone) -> None:
    """Count a done validate's verdict: a fail adds one, a pass resets."""
    step = db.get_one(StepRow, payload.step_id)
    if step.task_id is None or (task := _dev_task(db, step.task_id)) is None:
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


def _pr_merge_requested(db: Session, _row: FactRow, payload: PrMergeRequested) -> None:
    if (task := _dev_task(db, payload.task_id)) is not None:
        task.validate_failures = 0


def _item_arrived(db: Session, _row: FactRow, payload: ItemArrived) -> None:
    """Follow the PR's state on GitHub: merged or closed there."""
    if payload.kind not in {"pr_merged", "pr_closed"}:
        return
    if (task := _dev_task(db, payload.task_id)) is not None:
        task.pr_state = "merged" if payload.kind == "pr_merged" else "closed"


def _pr_merged(db: Session, _row: FactRow, payload: PrMerged) -> None:
    if (task := _dev_task(db, payload.task_id)) is not None:
        task.pr_state = "merged"


register_projector(ProjectCreated, _project_created)
register_projector(TaskCreated, _task_created)
register_projector(TaskActivated, _task_activated)
register_projector(TaskPrRecorded, _task_pr_recorded)
register_projector(TaskPlanAccepted, _task_plan_accepted)
register_projector(StepDone, _step_done)
register_projector(PrMergeRequested, _pr_merge_requested)
register_projector(ItemArrived, _item_arrived)
register_projector(PrMerged, _pr_merged)
