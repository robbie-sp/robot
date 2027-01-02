"""Stacked Tasks: a Task built on the branch of the Task beneath it.

This is the one module that owns the stack. A Task starts stacked while the Task
beneath waits at its merge (`schedule.stack_base`, `start_stacked`). When the
Task beneath merges, or pushes new commits, the Task above is rebased
(`restack`); when it is abandoned the Manager is asked what follows
(`beneath_abandoned`), and the owner approves its recommendation.
"""

import logging
from typing import TYPE_CHECKING, Literal, cast

from sqlalchemy import select

from core.history import FactContext, FactRow, append
from core.inbox import NoteAnswered, NoteRow, task_name
from core.tools.github import GitHubError
from core.work import StepRow, TaskRow
from development.manager import ask, github, schedule
from development.manager.notes import (
    info_note,
    reopen_failure_note,
    stack_failure_note,
)
from development.models import DevProjectRow, DevTaskRow, TaskStacked, project_id_of
from development.steps import RebaseConflict, StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import RebaseResult
    from development.manager.manager import Manager

logger = logging.getLogger(__name__)

RESTACK_FAILED = "restack failed"
BENEATH_ABANDONED = "beneath Task abandoned"
RELEASED_REASONS = {RESTACK_FAILED, BENEATH_ABANDONED}

type Restacked = Literal["unstacked", "waiting", "clean", "conflict", "failed"]


def _record(
    manager: Manager,
    db: Session,
    task: TaskRow,
    base_task_id: int | None,
    base_sha: str | None,
) -> None:
    """Append `TaskStacked`: the Task is now based on `base_task_id`, at `base_sha`."""
    append(
        db,
        TaskStacked(task_id=task.id, base_task_id=base_task_id, base_sha=base_sha),
        FactContext(
            principal=manager.name,
            app=manager.manifest.name,
            project_id=task.project_id,
            task_id=task.id,
        ),
    )


def start_stacked(
    manager: Manager, db: Session, task: TaskRow, beneath: TaskRow
) -> None:
    """Record that `task` is to be built on the branch of `beneath`, as it is now."""
    dev = db.get_one(DevTaskRow, beneath.id)
    if dev.branch is None:
        msg = f"task {beneath.id} has no branch to stack on"
        raise ValueError(msg)
    tip = manager.services.github.branch_tip(github.repo_of(db, beneath), dev.branch)
    _record(manager, db, task, beneath.id, tip)


def _recorded_bases(db: Session, task: TaskRow) -> list[str]:
    """Return every base recorded for the Task, newest first.

    The newest is not yet in the branch's history while a conflicting rebase onto
    it is unresolved, so a restack asks which of them the branch holds.
    """
    stacked = db.scalars(
        select(FactRow)
        .where(FactRow.task_id == task.id, FactRow.type == TaskStacked.__name__)
        .order_by(FactRow.id.desc())
    )
    payloads = (TaskStacked.model_validate(row.payload) for row in stacked)
    return [p.base_sha for p in payloads if p.base_sha is not None]


def _gone(db: Session, beneath: TaskRow) -> bool:
    """Whether the Task beneath merged or closed, so its branch is no longer a base."""
    if beneath.state in schedule.CLOSED_TASK_STATES:
        return True
    return db.get_one(DevTaskRow, beneath.id).pr_state in {"merged", "closed"}


def _running(db: Session, task: TaskRow) -> bool:
    """Whether a Step of the Task is active: a Session is working in its worktree."""
    return (
        db.scalars(
            select(StepRow.id).where(
                StepRow.task_id == task.id, StepRow.state == "active"
            )
        ).first()
        is not None
    )


def _awaiting_decision(db: Session, task: TaskRow) -> bool:
    """Whether the Manager or the owner has yet to decide about the abandoned base.

    That is a Manager Step about the Task that has not finished, or an open
    Note of the fork: the Manager's, or the owner's own from before the Manager
    judged it.
    """
    if ask.pending_for(db, project_id_of(task), task.id):
        return True
    notes = db.scalars(
        select(NoteRow).where(
            NoteRow.task_id == task.id,
            NoteRow.kind == "decide",
            NoteRow.state == "open",
        )
    )
    return any(
        n.provenance.get("stack") == "beneath_abandoned"
        or n.provenance.get("fork") == "beneath"
        for n in notes
    )


def _release(manager: Manager, db: Session, task: TaskRow) -> None:
    """Unblock the Task if the restack, or the wait for it, was what blocked it."""
    if task.state == "blocked" and task.blocked_reason in RELEASED_REASONS:
        manager.unblock_if_blocked(db, task.id)


def _failed(
    manager: Manager, db: Session, task: TaskRow, error: str, retry: str
) -> Restacked:
    """Block the Task on a Decide Note whose Retry redoes `retry`; change no state."""
    logger.warning("restacking task %d failed: %s", task.id, error)
    if task.state == "active":
        manager.block(db, task, RESTACK_FAILED)
    manager.note(db, stack_failure_note(task, error, retry))
    return "failed"


def _skipped(db: Session, above: TaskRow, dev: DevTaskRow) -> Restacked | None:
    """Return why the Task is not restacked now, or None if it is to be."""
    if dev.base_task_id is None or above.state in schedule.CLOSED_TASK_STATES:
        return "unstacked"
    if _awaiting_decision(db, above) or _running(db, above):
        return "waiting"
    return None


def restack(manager: Manager, db: Session, above: TaskRow) -> Restacked:
    """Rebase the Task above onto the tip of the Task beneath, or onto the base branch.

    Onto the beneath Task's branch while that Task is open, and only when its tip
    moved; onto the base branch once it merged or was abandoned. An abandoned
    base waits while its Decide Note is open (`beneath_abandoned`). A Task with an
    active Step waits too: the caller that sees that Step done asks again.

    A clean rebase records the new base, retargets the pull request when the base
    is now the base branch, tells the owner, and, if the Task was waiting for its
    base, asks for its merge. A conflict starts an execute Step, told the files.
    A failed retarget ends it there. A closed pull request waits: GitHub would not
    reopen it after the push.
    A GitHub or git failure changes nothing and blocks the Task on a Decide Note.
    """
    dev = db.get_one(DevTaskRow, above.id)
    if (skipped := _skipped(db, above, dev)) is not None:
        return skipped
    beneath = db.get_one(TaskRow, cast("int", dev.base_task_id))
    gone = _gone(db, beneath)
    link = None if gone else beneath.id
    if dev.branch is None:
        _record(manager, db, above, link, dev.base_sha)
        return "clean"
    try:
        result, onto, fork = _rebase(manager, db, above, beneath, gone=gone)
    except GitHubError as error:
        return _failed(manager, db, above, str(error), "restack")
    if isinstance(result, str):
        if result == "waiting":
            github.block_on_closed_pr(manager, db, above)
        return result
    _record(manager, db, above, link, result.base_sha)
    if result.conflicts:
        conflict = RebaseConflict(onto=onto, old_base_sha=fork, files=result.conflicts)
        _conflicted(manager, db, above, conflict)
        return "conflict"
    return _rebased(manager, db, above, onto, gone=gone)


def _rebased(
    manager: Manager, db: Session, above: TaskRow, onto: str, *, gone: bool
) -> Restacked:
    """Retarget the pull request if its base is gone; tell the owner, and go on."""
    if gone and not _retarget(manager, db, above):
        return "failed"
    manager.note(
        db,
        info_note(
            f"Restacked: {above.title}",
            f"{above.title!r} was rebased onto `{onto}`.",
            project_id=above.project_id,
            task_id=above.id,
        ),
    )
    if gone:
        _after_clean(manager, db, above)
    return "clean"


def _rebase(
    manager: Manager, db: Session, above: TaskRow, beneath: TaskRow, *, gone: bool
) -> tuple[RebaseResult | Literal["clean", "waiting"], str, str]:
    """Rebase the Task's branch from the recorded base it holds.

    Return the result, the branch it goes onto and the base it was rebased from.
    Nothing is rebased when the Task beneath is open and its tip is that base
    ("clean"), or when the Task's own pull request is closed ("waiting"). Raise
    `GitHubError` on any failure.
    """
    project = db.get_one(DevProjectRow, above.project_id)
    dev = db.get_one(DevTaskRow, above.id)
    onto = project.base_branch if gone else db.get_one(DevTaskRow, beneath.id).branch
    if onto is None:
        msg = f"task {beneath.id} has no branch"
        raise ValueError(msg)
    bases = _recorded_bases(db, above)
    if not bases or dev.branch is None:
        msg = f"the tip task {above.id} was built on is not recorded"
        raise GitHubError(msg)
    github_tool = manager.services.github
    fork = github_tool.fork_point(project.repo, dev.branch, bases)
    if not gone and github_tool.branch_tip(project.repo, onto) == fork:
        return "clean", onto, fork
    if (
        dev.pr_number is not None
        and github_tool.pr_view(project.repo, dev.pr_number).state == "closed"
    ):
        return "waiting", onto, fork
    result = github_tool.rebase_branch(project.repo, dev.branch, onto, fork)
    return result, onto, fork


def _conflicted(
    manager: Manager, db: Session, task: TaskRow, conflict: RebaseConflict
) -> None:
    """Hand a conflicting rebase to an execute Step, which resolves it and pushes."""
    if task.state == "blocked" and task.blocked_reason in {
        github.AWAITING_BASE_MERGE,
        github.PR_CLOSED,
        *RELEASED_REASONS,
    }:
        manager.unblock_if_blocked(db, task.id)
    manager.start_step(
        db,
        "execute",
        project_id_of(task),
        task.id,
        StepInput(rebase_conflict=conflict),
    )


def _retarget(manager: Manager, db: Session, task: TaskRow) -> bool:
    """Point the Task's pull request at the base branch; on failure, say so.

    Return whether it is done. A rebase that pushed is already recorded, so Retry
    redoes only this.
    """
    dev = db.get_one(DevTaskRow, task.id)
    if dev.pr_number is None:
        return True
    project = db.get_one(DevProjectRow, task.project_id)
    try:
        manager.services.github.pr_set_base(
            project.repo, dev.pr_number, project.base_branch
        )
    except GitHubError as error:
        _failed(manager, db, task, str(error), "retarget")
        return False
    return True


def _reopen(manager: Manager, db: Session, task: TaskRow) -> None:
    """Reopen the pull request GitHub closed with its base branch, then go on.

    Reopening comes first, since the push of a restack would prevent it.
    """
    number = github.pr_number(db, task)
    try:
        manager.services.github.pr_reopen(github.repo_of(db, task), number)
    except GitHubError as error:
        manager.note(db, reopen_failure_note(task, number, str(error)))
        return
    if restack(manager, db, task) == "unstacked":
        _after_clean(manager, db, task)


def _after_clean(manager: Manager, db: Session, task: TaskRow) -> None:
    """Ask for the merge a Task was waiting for its base to allow, or unblock it."""
    if task.state != "blocked":
        return
    if task.blocked_reason == github.AWAITING_BASE_MERGE:
        github.request_merge(
            manager, db, task, github.latest_step(db, task, "validate")
        )
    elif task.blocked_reason == github.PR_CLOSED:
        github.resume_merge(manager, db, task)
    else:
        _release(manager, db, task)


def restack_above(manager: Manager, db: Session, beneath: TaskRow) -> Restacked | None:
    """Restack each open Task built on `beneath`; return the last result, if any.

    Called when `beneath` merged, or pushed new commits. Depth two means one Task
    above, so the result is that Task's.
    """
    result: Restacked | None = None
    for above in _above(db, beneath):
        result = restack(manager, db, above)
    return result


def _above(db: Session, beneath: TaskRow) -> list[TaskRow]:
    """Return the open Tasks built on `beneath`."""
    return list(
        db.scalars(
            select(TaskRow)
            .join(DevTaskRow, DevTaskRow.task_id == TaskRow.id)
            .where(
                DevTaskRow.base_task_id == beneath.id,
                TaskRow.state.not_in(schedule.CLOSED_TASK_STATES),
            )
            .order_by(TaskRow.id)
        )
    )


def beneath_closed(db: Session, task: TaskRow) -> bool:
    """Whether the Task is stacked on a Task that merged or closed meanwhile."""
    dev = db.get_one(DevTaskRow, task.id)
    if dev.base_task_id is None:
        return False
    return _gone(db, db.get_one(TaskRow, dev.base_task_id))


def settled_by_restack(manager: Manager, db: Session, task: TaskRow) -> bool:
    """Restack a Task whose base merged meanwhile; return whether to leave it there.

    A restack that had to wait for a question about the Task is asked for by nothing
    else once the answer goes straight to the merge. A conflict or a failure says
    itself what follows, and so does the restack of a Task blocked on its base or its
    closed pull request, which asks for the merge when it ends clean.
    """
    if not beneath_closed(db, task):
        return False
    goes_on = task.blocked_reason in {github.AWAITING_BASE_MERGE, github.PR_CLOSED}
    return restack(manager, db, task) in {"conflict", "failed"} or goes_on


def beneath_abandoned(
    manager: Manager, db: Session, beneath: TaskRow, fact_id: int
) -> None:
    """Ask the Manager what to do with each Task built on the abandoned `beneath`.

    The Task above is blocked until its Note is answered. `fact_id` is the
    abandonment: one question per Task above.
    """
    for above in _above(db, beneath):
        if above.state == "active":
            manager.block(db, above, BENEATH_ABANDONED)
        manager.ask(db, project_id_of(above), above.id, "beneath", fact_id)


def answered(
    manager: Manager, db: Session, note: NoteRow, answer: NoteAnswered
) -> bool:
    """Act on the owner's answer to a stacking Note; return whether it was one.

    A "beneath Task abandoned" Note raised before the Manager judged the fork
    is answered here as well. Retry redoes what failed. Rebase restacks onto
    the base branch, which drops the abandoned Task's commits. Re-plan does
    that, then plans the Task again with
    guidance naming the abandoned Task. Abandon is left to the caller.
    """
    if note.provenance.get("stack") is None or note.task_id is None:
        return False
    task = db.get_one(TaskRow, note.task_id)
    if task.state in schedule.CLOSED_TASK_STATES:
        return True
    match answer.response:
        case "retry":
            _retry(manager, db, task, note.provenance["stack"])
        case "rebase":
            restack(manager, db, task)
        case "re_plan":
            replan(
                manager,
                db,
                task,
                db.get_one(TaskRow, int(note.provenance["beneath_id"])),
            )
        case _:
            return False
    return True


def _retry(manager: Manager, db: Session, task: TaskRow, failed: str) -> None:
    """Redo what failed; go on from the Step whose end the failure stopped at.

    That Step was done and never judged, so nothing else would follow it.
    """
    stopped = task.blocked_reason == RESTACK_FAILED
    match failed:
        case "retarget":
            if _retarget(manager, db, task):
                _after_clean(manager, db, task)
        case "reopen":
            _reopen(manager, db, task)
        case _:
            restack(manager, db, task)
    if not stopped or task.state != "active":
        return
    step = db.scalars(
        select(StepRow)
        .where(StepRow.task_id == task.id)
        .order_by(StepRow.id.desc())
        .limit(1)
    ).one()
    if step.state == "done":
        manager.rerun_step(db, step, StepInput.from_json(step.input))


def replan(manager: Manager, db: Session, task: TaskRow, beneath: TaskRow) -> None:
    """Restack the Task onto the base branch, then plan it again.

    A conflict or failure is handled first and the plan is not asked for.
    """
    if task.state == "blocked" and task.blocked_reason == github.AWAITING_BASE_MERGE:
        manager.unblock_if_blocked(db, task.id)
    if restack(manager, db, task) in {"conflict", "failed"}:
        return
    _release(manager, db, task)
    manager.start_step(
        db,
        "plan",
        project_id_of(task),
        task.id,
        StepInput(
            guidance=(
                f"{task_name(beneath.title, beneath.id)} was abandoned. This "
                "Task was built on its branch and is now rebased onto the base "
                "branch without that work; plan it again without relying on it."
            )
        ),
    )
