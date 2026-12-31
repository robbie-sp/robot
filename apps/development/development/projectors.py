"""Projectors writing Development's tables from Core's Facts.

Importing this module registers them. Each acts only on the Development app's
Projects and Tasks.
"""

from typing import TYPE_CHECKING, cast

from sqlalchemy import select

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
from development import base_checks, documents
from development.documents import DocumentStored
from development.models import (
    DevDocumentRow,
    DevProjectRow,
    DevProjectSubject,
    DevRepositoryRow,
    DevTaskRow,
    TaskStacked,
)
from development.slug import slugify

if TYPE_CHECKING:
    from collections.abc import Mapping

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


def _task_stacked(db: Session, row: FactRow, payload: TaskStacked) -> None:
    """Record the Task's base: the Task beneath it, and the tip it was built on."""
    if row.app != APP:
        return
    dev_task = db.get_one(DevTaskRow, payload.task_id)
    dev_task.base_task_id = payload.base_task_id
    dev_task.base_sha = payload.base_sha


def _step_accepted(db: Session, _row: FactRow, payload: StepAccepted) -> None:
    """Accept the Step's document; a Task's validate rounds start again."""
    step = db.get_one(StepRow, payload.step_id)
    if step.app != APP:
        return
    document = db.scalars(
        select(DevDocumentRow).where(DevDocumentRow.step_id == step.id)
    ).first()
    if document is not None:
        documents.supersede(
            db, document.project_id, document.task_id, document.kind, "accepted"
        )
        document.state = "accepted"
    if step.task_id is not None and (task := _dev_task(db, step.task_id)) is not None:
        task.validate_failures = 0


def _stage_document(db: Session, step: StepRow, result: Mapping[str, object]) -> None:
    """Stage the document a done design or plan Step wrote, from its outcome.

    A Task's Step writes its `task_plan`; a Project's design Step, its
    `project_design`.

    `parse_outcome` put the text of the Session's `document.md` in the outcome.
    A Step whose outcome has none (Core's own tests append `StepDone` directly)
    wrote none, so stages none.
    """
    text = result.get("document")
    if not text:
        return
    project_id, task_id = cast("int", step.project_id), step.task_id
    kind = documents.PROJECT_DESIGN if task_id is None else documents.TASK_PLAN
    documents.supersede(db, project_id, task_id, kind, "staged")
    db.add(
        DevDocumentRow(
            project_id=project_id,
            task_id=task_id,
            kind=kind,
            version=documents.next_version(db, project_id, task_id, kind),
            state="staged",
            step_id=step.id,
            body=cast("str", text),
        )
    )


def _document_stored(db: Session, row: FactRow, payload: DocumentStored) -> None:
    """Record a document no Step wrote, in the state the Fact names.

    It supersedes the earlier version in that same state.
    """
    if row.app != APP or row.project_id is None:
        return
    documents.supersede(
        db, row.project_id, payload.task_id, payload.kind, payload.state
    )
    db.add(
        DevDocumentRow(
            project_id=row.project_id,
            task_id=payload.task_id,
            kind=payload.kind,
            version=documents.next_version(
                db, row.project_id, payload.task_id, payload.kind
            ),
            state=payload.state,
            step_id=None,
            body=payload.text,
        )
    )


def _step_done(db: Session, _row: FactRow, payload: StepDone) -> None:
    """Record an execute's PR, once `parse_outcome` checked it; count verdicts.

    A failed verdict adds one to the count; a pass resets it.
    """
    step = db.get_one(StepRow, payload.step_id)
    if step.app != APP:
        return
    if step.task_id is None:
        if step.kind == "design" and payload.result["status"] == "done":
            _stage_document(db, step, payload.result)
        return
    task = db.get_one(DevTaskRow, step.task_id)
    if step.kind in {"design", "plan"} and payload.result["status"] == "done":
        _stage_document(db, step, payload.result)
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


def _record_base(db: Session, row: FactRow, payload: ItemArrived) -> None:
    """Record the base branch as red or green, as its item says."""
    change = base_checks.parse_change(payload.external_id)
    db.merge(
        DevRepositoryRow(
            repo=change.repo,
            branch=change.branch,
            red=change.kind == base_checks.RED_KIND,
            item_id=row.id,
        )
    )


def _item_arrived(db: Session, row: FactRow, payload: ItemArrived) -> None:
    """Follow GitHub: a PR merged or closed there, a base branch red or green."""
    if row.app == APP and payload.kind in base_checks.BASE_KINDS:
        _record_base(db, row, payload)
        return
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
register_projector(TaskStacked, _task_stacked)
register_projector(StepAccepted, _step_accepted)
register_projector(StepDone, _step_done)
register_projector(DocumentStored, _document_stored)
register_projector(PrMergeRequested, _pr_merge_requested)
register_projector(ItemArrived, _item_arrived)
register_projector(PrMerged, _pr_merged)
register_projector(PrClosed, _pr_closed)
