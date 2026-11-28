"""Reactions to GitHub: PR comments, merges and closes, and requesting a merge."""

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.sources import ItemArrived, ItemRow, ItemsMarkHandledRequested
from core.tools.github import GitHubError, PrMergeRequested, touches
from core.work import (
    StepRow,
    TaskCompleteRequested,
    TaskRow,
)
from development.manager.notes import github_failure_note, info_note
from development.models import DevProjectRow, DevTaskRow
from development.steps import CommentRef, StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactRow
    from development.manager.manager import Manager

logger = logging.getLogger(__name__)

COMMENT_KINDS = ("pr_comment", "review_comment", "review")
STARTED_TASK_STATES = ("active", "blocked")
COMMENTS_ARRIVED = "PR comments arrived"
PR_CLOSED = "PR closed on GitHub"


def _repo(db: Session, task: TaskRow) -> str:
    return db.get_one(DevProjectRow, task.project_id).repo


def _pr_number(db: Session, task: TaskRow) -> int:
    number = db.get_one(DevTaskRow, task.id).pr_number
    if number is None:
        msg = f"task {task.id} has no PR"
        raise ValueError(msg)
    return number


def _touches(manager: Manager, repo: str, number: int) -> tuple[bool, bool]:
    """Whether the PR touches `platform/`, and whether it touches Core."""
    files = manager.services.github.pr_files(repo, number)
    return touches(repo, manager.services.config.core_repo, files)


def request_merge(  # noqa: PLR0913, PLR0917
    manager: Manager,
    db: Session,
    task: TaskRow,
    step_id: int,
    summary: str,
    findings: list[str],
) -> None:
    """Request the Task's PR be merged, at the gate its files call for.

    If GitHub fails reading the files (here or in Core's check of the Request,
    which runs before anything is logged), the Task blocks on a Decide Note
    whose Retry reruns Step `step_id`.
    """
    repo = _repo(db, task)
    number = _pr_number(db, task)
    try:
        touches_platform, touches_core = _touches(manager, repo, number)
        manager.submit(
            db,
            PrMergeRequested(
                task_id=task.id,
                repo=repo,
                pr_number=number,
                touches_platform=touches_platform,
                touches_core=touches_core,
                summary=summary,
                findings=findings,
            ),
            project_id=task.project_id,
            task_id=task.id,
            step_id=step_id,
        )
    except GitHubError as error:
        manager.block(db, task, "GitHub failed")
        manager.note(db, github_failure_note(task, step_id, str(error)))


def execute_with_comments(manager: Manager, db: Session, task: TaskRow) -> bool:
    """Start execute with the Task's unhandled comment items, if it has any.

    Return whether it did; the items are marked handled.
    """
    items = list(
        db.scalars(
            select(ItemRow)
            .where(
                ItemRow.task_id == task.id,
                ItemRow.kind.in_(COMMENT_KINDS),
                ItemRow.handled.is_(False),
            )
            .order_by(ItemRow.id)
        )
    )
    if not items:
        return False
    comments = [
        CommentRef(
            item_id=str(item.id),
            author=item.originator,
            body=item.body,
            url=item.url,
            path=item.path,
            line=item.line,
        )
        for item in items
    ]
    manager.start_step(
        db, "execute", task.project_id, task.id, StepInput(comments=comments)
    )
    manager.submit(
        db,
        ItemsMarkHandledRequested(item_ids=[item.id for item in items]),
        project_id=task.project_id,
        task_id=task.id,
    )
    return True


def _withdraw_held_merge(
    manager: Manager, db: Session, task: TaskRow, reason: str
) -> bool:
    """Withdraw the Task's held merge Request and clear its Note; return if any."""
    held = manager.withdraw_held(
        db, reason, task_id=task.id, request_type=PrMergeRequested.__name__
    )
    for request in held:
        if request.note_id is None:
            msg = f"held Request {request.id} has no Note"
            raise ValueError(msg)
        manager.clear_note(db, request.note_id, reason)
    return bool(held)


def _comment_arrived(manager: Manager, db: Session, task: TaskRow) -> None:
    """Take the PR back from its merge gate and execute the comments when free.

    Comments wait while a Step of the Task is pending or active, or while the
    Task is blocked for another reason; they are picked up before the next merge.
    An execute started while another Step of the Project runs waits its turn in
    the Session runner.
    """
    if _withdraw_held_merge(manager, db, task, COMMENTS_ARRIVED):
        manager.unblock_if_blocked(db, task.id)
    running = db.scalars(
        select(StepRow.id).where(
            StepRow.task_id == task.id,
            StepRow.state.in_(("pending", "active")),
        )
    ).first()
    if running is None and task.state == "active":
        execute_with_comments(manager, db, task)


def _pr_merged(manager: Manager, db: Session, task: TaskRow) -> None:
    """Complete a Task whose PR the owner merged on GitHub, as Core would.

    If GitHub fails reading the PR's files, a PR in Core's repo is taken to
    have touched Core, so the owner is offered a restart.
    """
    _withdraw_held_merge(manager, db, task, "PR merged on GitHub")
    repo = _repo(db, task)
    number = _pr_number(db, task)
    try:
        _, touched_core = _touches(manager, repo, number)
    except GitHubError:
        logger.exception("reading the files of %s#%d failed", repo, number)
        touched_core = repo == manager.services.config.core_repo
    manager.submit(
        db,
        TaskCompleteRequested(
            task_id=task.id, pr_number=number, touched_core=touched_core
        ),
        project_id=task.project_id,
        task_id=task.id,
    )


def _pr_closed(manager: Manager, db: Session, task: TaskRow) -> None:
    """Abandon a Task whose PR was closed on GitHub, and tell the owner.

    The owner didn't choose this in the inbox, so an Info Note says so.
    """
    if not manager.abandon_task(db, task.id, PR_CLOSED):
        return
    manager.note(
        db,
        info_note(
            f"Task abandoned: {task.title}",
            PR_CLOSED,
            project_id=task.project_id,
            task_id=task.id,
        ),
    )


def item_arrived(
    manager: Manager, db: Session, _fact: FactRow, item: ItemArrived
) -> None:
    """React to an unhandled item on a started Task's PR."""
    task = db.get_one(TaskRow, item.task_id)
    if item.handled or task.state not in STARTED_TASK_STATES:
        return
    match item.kind:
        case "pr_merged":
            _pr_merged(manager, db, task)
        case "pr_closed":
            _pr_closed(manager, db, task)
        case _:
            _comment_arrived(manager, db, task)
