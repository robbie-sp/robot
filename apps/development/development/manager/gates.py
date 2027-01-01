"""Reactions to Policy and the owner deciding the Manager's gated Requests."""

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow, payload_of
from core.inbox import trust_note
from core.route import (
    Request,
    RequestAllowed,
    RequestApproved,
    RequestDeclined,
    RequestHeld,
    RequestRow,
)
from core.tools.github import GitHubError, PrMergeRequested
from core.work import (
    ProjectPlanChangeRequested,
    ProjectRow,
    StepAcceptRequested,
    StepRow,
    TaskRow,
)
from development.documents import TASK_PLAN, latest
from development.manager import github, projects, schedule
from development.manager.note_images import vet_images
from development.manager.notes import (
    info_note,
    pr_note,
    project_plan_note,
    project_review_note,
    review_note,
)
from development.manager.review_note import review_body
from development.models import DevDocumentRow, DevTaskRow
from development.outcomes import ProjectReviewOutcome, ValidateOutcome
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.inbox import NoteRaiseRequested
    from development.manager.manager import Manager

logger = logging.getLogger(__name__)

type TaskGated = StepAcceptRequested | PrMergeRequested


def _request(db: Session, request_id: int) -> tuple[FactRow, Request]:
    row = db.get_one(FactRow, request_id)
    request = payload_of(row)
    if not isinstance(request, Request):
        msg = f"Fact {request_id} is a {row.type}, not a Request"
        raise TypeError(msg)
    return row, request


def _project_gated(db: Session, request: Request) -> bool:
    """Whether the Request is held at a gate of a Project (not a Task) Step."""
    if isinstance(request, ProjectPlanChangeRequested):
        return True
    return (
        isinstance(request, StepAcceptRequested)
        and db.get_one(StepRow, request.step_id).task_id is None
    )


def _task_gated(request: Request) -> TaskGated:
    if not isinstance(request, StepAcceptRequested | PrMergeRequested):
        msg = f"{type(request).__name__} is not held at a Task gate"
        raise TypeError(msg)
    return request


def _gated_task_id(row: FactRow) -> int:
    """Return the Task a Task-gated Request is about, named by its context."""
    if row.task_id is None:
        msg = f"Request {row.id} names no Task"
        raise ValueError(msg)
    return row.task_id


def _touched(manager: Manager, request: PrMergeRequested) -> list[str] | None:
    """Return the paths the PR changes, or None where GitHub would not say.

    Core read them moments ago to set the Request's `touches_*` flags, so this
    normally comes from a warm cache; a failure is reported in the Note rather
    than failing the gate.
    """
    try:
        return manager.services.github.pr_files(request.repo, request.pr_number)
    except GitHubError:
        logger.exception(
            "reading the files of %s#%d failed", request.repo, request.pr_number
        )
        return None


def _description(manager: Manager, request: PrMergeRequested) -> str | None:
    """Return the PR's description, or None where GitHub would not say.

    A failure is reported in the Note rather than failing the gate, as `_touched`.
    """
    try:
        return manager.services.github.pr_view(request.repo, request.pr_number).body
    except GitHubError:
        logger.exception(
            "reading the description of %s#%d failed", request.repo, request.pr_number
        )
        return None


def _staged_plan(db: Session, step: StepRow) -> str:
    """Return the text of the document the design or plan Step wrote."""
    version = db.scalars(
        select(DevDocumentRow).where(DevDocumentRow.step_id == step.id)
    ).one()
    return version.body


def _review_note(
    manager: Manager, db: Session, request_id: int, request: Request
) -> NoteRaiseRequested:
    match request:
        case ProjectPlanChangeRequested():
            project = db.get_one(ProjectRow, request.project_id)
            tasks = list(
                db.scalars(select(TaskRow).where(TaskRow.project_id == project.id))
            )
            return project_plan_note(project, tasks, request_id, request)
        case StepAcceptRequested():
            step = db.get_one(StepRow, request.step_id)
            if step.task_id is None:
                project = db.get_one(ProjectRow, step.project_id)
                if step.kind == "review":
                    return project_review_note(
                        project,
                        request_id,
                        request,
                        ProjectReviewOutcome.model_validate(step.result),
                        schedule.review_round(db, project.id),
                    )
                return review_note(
                    "design",
                    project,
                    None,
                    request_id,
                    request,
                    vet_images(
                        _staged_plan(db, step), github.project_repo(db, project.id)
                    ),
                )
            task = db.get_one(TaskRow, step.task_id)
            return review_note(
                "plan" if step.kind == "plan" else "design",
                db.get_one(ProjectRow, task.project_id),
                task,
                request_id,
                request,
                vet_images(_staged_plan(db, step), github.repo_of(db, task)),
            )
        case PrMergeRequested():
            task = db.get_one(TaskRow, _gated_task_id(db.get_one(FactRow, request_id)))
            design = (
                None
                if task.project_id is None
                else latest(db, task.project_id, task.id, TASK_PLAN, "accepted")
            )
            return pr_note(
                task,
                db.get_one(DevTaskRow, task.id),
                request_id,
                request,
                review_body(db, task.id, _touched(manager, request)),
                _description(manager, request),
                None if design is None else design.version,
                passed=_passed(db, request_id),
            )
        case _:
            msg = f"no Review Note for {type(request).__name__}"
            raise TypeError(msg)


def _held_for_trust(db: Session, request_id: int) -> bool:
    """Whether the Request was held for trust, which no gate reaction handles."""
    below_trust = db.scalars(
        select(FactRow.payload["below_trust"].as_boolean()).where(
            FactRow.type == "RequestHeld",
            FactRow.payload["request_id"].as_integer() == request_id,
        )
    ).first()
    return bool(below_trust)


def _passed(db: Session, request_id: int) -> bool:
    """Whether the validate Step that asked for the merge passed."""
    step_id = db.get_one(FactRow, request_id).step_id
    outcome = ValidateOutcome.model_validate(db.get_one(StepRow, step_id).result)
    return outcome.verdict == "pass"


def _retired_validate(step: StepRow) -> bool:
    """Whether the Step is a Project validate, which the Project review replaced.

    The upgrade withdraws its gate (`retire.retire_closing_review`), so no Note
    is raised for it.
    """
    return step.task_id is None and step.kind == "validate"


def request_held(
    manager: Manager, db: Session, _fact: FactRow, held: RequestHeld
) -> None:
    """Raise the gate's Review Note; a Task gate also blocks the Task on the owner.

    A Request held for trust gets Core's trust Note instead, and blocks nothing:
    its Session is still running.

    Ignored once the gated Step's Task is closed or its Project inactive: the
    Manager can read this Fact after the owner abandoned them. It is ignored for
    an old Project validate Step too. It is ignored for a Request already decided
    (withdrawn, say, by an earlier Fact's reaction): no Note can hold it.
    """
    if db.get_one(RequestRow, held.request_id).state != "held":
        return
    row, request = _request(db, held.request_id)
    step = db.get_one(StepRow, row.step_id)
    if not schedule.step_is_live(db, step) or _retired_validate(step):
        return
    if held.below_trust:
        manager.note(db, trust_note(db, held))
        return
    manager.note(db, _review_note(manager, db, held.request_id, request))
    if _project_gated(db, request):
        return
    _task_gated(request)
    task = db.get_one(TaskRow, _gated_task_id(row))
    manager.block(db, task, f"awaiting approval: {held.gate}")


def _reported_note(
    db: Session, row: FactRow, request: Request, gate: str
) -> NoteRaiseRequested:
    footer = f"\n\nDone without asking: `{gate}` is at act and report."
    if isinstance(request, ProjectPlanChangeRequested):
        project = db.get_one(ProjectRow, request.project_id)
        return info_note(
            f"Plan changed: {project.title}",
            request.summary + footer,
            project_id=project.id,
        )
    if isinstance(request, StepAcceptRequested) and _project_gated(db, request):
        project = db.get_one(ProjectRow, row.project_id)
        kind = db.get_one(StepRow, request.step_id).kind
        verb = "reviewed" if kind == "review" else "design accepted"
        return info_note(
            f"Project {verb}: {project.title}",
            request.summary + footer,
            project_id=project.id,
        )
    gated = _task_gated(request)
    task = db.get_one(TaskRow, _gated_task_id(row))
    if isinstance(gated, StepAcceptRequested):
        kind = db.get_one(StepRow, gated.step_id).kind
        title = f"Task {kind} accepted: {task.title}"
    else:
        title = f"Merging: {task.title}"
    return info_note(
        title, gated.summary + footer, project_id=task.project_id, task_id=task.id
    )


def request_allowed(
    manager: Manager, db: Session, _fact: FactRow, allowed: RequestAllowed
) -> None:
    """Tell the owner a gate at `act_and_report` let a Request through."""
    if allowed.level != "act_and_report" or allowed.gate is None:
        return
    row, request = _request(db, allowed.request_id)
    manager.note(db, _reported_note(db, row, request, allowed.gate))


def request_approved(
    manager: Manager, db: Session, _fact: FactRow, approved: RequestApproved
) -> None:
    """Unblock a Task held at its plan gate; a Project gate has none to unblock.

    An approved merge leaves its Task blocked: `PrMerged` completes it,
    `PrMergeFailed` unblocks it to execute again, and `PrMergeAwaitingChecks`
    changes what it waits for.
    """
    row, request = _request(db, approved.request_id)
    if _held_for_trust(db, approved.request_id):
        return
    if _project_gated(db, request) or isinstance(request, PrMergeRequested):
        return
    _task_gated(request)
    manager.unblock_if_blocked(db, _gated_task_id(row))


def _request_changes(
    manager: Manager, db: Session, row: FactRow, request: Request, feedback: str
) -> None:
    """Rerun the work the owner wants changed, with the owner's feedback.

    Changes to a PR go to an execute Step, without the comments of originators
    below Trusted, which stay unhandled; changes to a plan rerun its plan Step,
    keeping that Step's input.
    """
    if isinstance(request, PrMergeRequested):
        task = db.get_one(TaskRow, _gated_task_id(row))
        manager.unblock_if_blocked(db, task.id)
        github.ingest_pr_comments(manager, db, task)
        item_ids = github.requested_changes_item_ids(db, task)
        github.start_execute(manager, db, task, feedback, item_ids=item_ids)
        return
    held = db.get_one(StepRow, row.step_id)
    if held.task_id is not None:
        manager.unblock_if_blocked(db, held.task_id)
    inp = StepInput.from_json(held.input).model_copy(update={"feedback": feedback})
    manager.rerun_step(db, held, inp)


def _project_id(row: FactRow) -> int:
    if row.project_id is None:
        msg = f"Request {row.id} names no Project"
        raise ValueError(msg)
    return row.project_id


def _declined_plan(manager: Manager, db: Session, request: Request) -> None:
    """Ask the owner what follows a declined plan of a review's recommendations."""
    if not isinstance(request, ProjectPlanChangeRequested):
        return
    step = db.get_one(StepRow, request.step_id)
    if StepInput.from_json(step.input).review_step_id is not None:
        projects.raise_unplanned_review(
            manager, db, step, request.summary, declined=True
        )


def request_declined(
    manager: Manager, db: Session, _fact: FactRow, declined: RequestDeclined
) -> None:
    """Act on the owner's other responses to a Review Note."""
    row, request = _request(db, declined.request_id)
    if _held_for_trust(db, declined.request_id):
        return
    match declined.response:
        case "request_changes":
            if declined.text is None:
                msg = f"request_changes on Request {row.id} has no text"
                raise ValueError(msg)
            _request_changes(manager, db, row, request, declined.text)
        case "decline":
            _declined_plan(manager, db, request)
        case "accept_project":
            projects.complete_project(manager, db, _project_id(row))
        case "abandon_task":
            gated = _task_gated(request)
            manager.abandon_task(
                db, _gated_task_id(row), f"Owner abandoned the Task at {gated.gate()}"
            )
        case "abandon_project":
            manager.abandon_project(db, _project_id(row), "Owner abandoned the Project")
        case response:
            msg = f"unknown response {response!r} to Request {row.id}"
            raise ValueError(msg)
