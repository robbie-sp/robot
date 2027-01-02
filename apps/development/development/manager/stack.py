"""Stacked Tasks: a Task built on the branch of the Task beneath it.

This is the one module that owns the stack. A Task starts stacked while the Task
beneath waits at its merge (`schedule.stack_base`, `start_stacked`). When the
Task beneath merges, or pushes new commits, the Task above takes them in by a
merge (`restack`); when it is abandoned the Manager is asked what follows
(`beneath_abandoned`), and the owner approves its recommendation.
"""

import logging
from typing import TYPE_CHECKING, Literal, cast

from sqlalchemy import select

from core.history import FactContext, append
from core.inbox import NoteAnswered, NoteRow, task_name
from core.tools.github import BranchUpdate, GitHubError
from core.work import StepRow, TaskRow
from development.manager import ask, github, schedule
from development.manager.notes import (
    info_note,
    reopen_failure_note,
    stack_failure_note,
)
from development.models import (
    DevProjectRow,
    DevTaskRow,
    TaskStacked,
    project_id_of,
)
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import MergeConflict
    from development.manager.manager import Manager

logger = logging.getLogger(__name__)

RESTACK_FAILED = "restack failed"
BENEATH_ABANDONED = "beneath Task abandoned"
RELEASED_REASONS = {RESTACK_FAILED, BENEATH_ABANDONED}

type Restacked = Literal["unstacked", "waiting", "clean", "conflict", "failed"]


def _record(
    manager: Manager, db: Session, task: TaskRow, base_task_id: int | None
) -> None:
    """Append `TaskStacked`: the Task is now based on `base_task_id`."""
    append(
        db,
        TaskStacked(task_id=task.id, base_task_id=base_task_id),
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
    """Record that `task` is to be built on the branch of `beneath`."""
    # Moving off that branch later goes by its pull request.
    if db.get_one(DevTaskRow, beneath.id).pr_number is None:
        msg = f"task {beneath.id} has no PR to stack on"
        raise ValueError(msg)
    _record(manager, db, task, beneath.id)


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


def _conflict_queued(db: Session, task: TaskRow) -> bool:
    """Whether a Step given a conflicting merge of the Task's has yet to start."""
    queued = db.scalars(
        select(StepRow).where(StepRow.task_id == task.id, StepRow.state == "pending")
    )
    return any(StepInput.from_json(s.input).merge_conflict is not None for s in queued)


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
    if (
        _awaiting_decision(db, above)
        or _running(db, above)
        or _conflict_queued(db, above)
    ):
        return "waiting"
    return None


def restack(manager: Manager, db: Session, above: TaskRow) -> Restacked:
    """Merge what the Task is built on into its branch, as that is now.

    That is the branch of the Task beneath while it is open, else the base branch,
    which then takes its place (`GitHubTool.update_branch`). Only git is asked how
    far the branch has got, so a restack that was missed or failed is made good by
    the next. An abandoned base waits while its Decide Note is open
    (`beneath_abandoned`). A Task with an active Step, or a queued one already
    given a conflicting merge, waits too: the caller that sees that Step done asks
    again. So does a closed pull request, to which nothing is pushed.

    A conflict starts an execute Step, told the commit to merge. A clean merge onto
    the base branch records the Task as unstacked, retargets the pull request and,
    if the Task was waiting for its base, asks for its merge. A GitHub or git
    failure changes nothing and blocks the Task on a Decide Note.
    """
    dev = db.get_one(DevTaskRow, above.id)
    if (skipped := _skipped(db, above, dev)) is not None:
        return skipped
    beneath = db.get_one(TaskRow, cast("int", dev.base_task_id))
    gone = _gone(db, beneath)
    onto = _onto(db, above, beneath, gone=gone)
    replaced = db.get_one(DevTaskRow, beneath.id).pr_number if gone else None
    try:
        update = _merge_into(manager, db, above, onto, replaced)
    except GitHubError as error:
        return _failed(manager, db, above, str(error), "restack")
    if update is None:
        github.block_on_closed_pr(manager, db, above)
        return "waiting"
    if update.conflict:
        _conflicted(manager, db, above, update.conflict)
        return "conflict"
    if gone:
        _record(manager, db, above, None)
        if not _retarget(manager, db, above):
            return "failed"
        _tell_restacked(manager, db, above, onto)
        _after_clean(manager, db, above)
    elif update.updated:
        _tell_restacked(manager, db, above, onto)
    return "clean"


def _onto(db: Session, above: TaskRow, beneath: TaskRow, *, gone: bool) -> str:
    """Return the branch the Task is built on now: beneath's, or the base branch."""
    if gone:
        return db.get_one(DevProjectRow, above.project_id).base_branch
    branch = db.get_one(DevTaskRow, beneath.id).branch
    if branch is None:
        msg = f"task {beneath.id} has no branch"
        raise ValueError(msg)
    return branch


def _merge_into(
    manager: Manager, db: Session, task: TaskRow, onto: str, replaced: int | None
) -> BranchUpdate | None:
    """Update the Task's branch from `onto`; None while its pull request is closed.

    `replaced` is as `GitHubTool.update_branch` takes it. Raise `GitHubError` on any
    failure. A Task with no branch has nothing to update.
    """
    dev = db.get_one(DevTaskRow, task.id)
    if dev.branch is None:
        return BranchUpdate(updated=False)
    repo = github.repo_of(db, task)
    tool = manager.services.github
    if (
        dev.pr_number is not None
        and tool.pr_view(repo, dev.pr_number).state == "closed"
    ):
        return None
    return tool.update_branch(repo, dev.branch, onto, replaced)


def _tell_restacked(manager: Manager, db: Session, task: TaskRow, onto: str) -> None:
    """Tell the owner the Task's branch now holds `onto`."""
    manager.note(
        db,
        info_note(
            f"Restacked: {task.title}",
            f"{task.title!r} is now up to date with `{onto}`.",
            project_id=task.project_id,
            task_id=task.id,
        ),
    )


def left_unmerged(manager: Manager, db: Session, task: TaskRow, step: StepRow) -> bool:
    """Whether `step` was given a conflicting merge and did not make it; if so, ask.

    A restack would otherwise start the same execute Step again, and again.
    """
    conflict = StepInput.from_json(step.input).merge_conflict
    if conflict is None:
        return False
    dev = db.get_one(DevTaskRow, task.id)
    try:
        if manager.services.github.branch_holds(
            github.repo_of(db, task), str(dev.branch), conflict.merge
        ):
            return False
        error = f"The Step was to merge {conflict.merge} into the branch and did not."
    except GitHubError as failure:
        error = str(failure)
    _failed(manager, db, task, error, "restack")
    return True


def _conflicted(
    manager: Manager, db: Session, task: TaskRow, conflict: MergeConflict
) -> None:
    """Hand a conflicting merge to an execute Step, which resolves it and pushes."""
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
        StepInput(merge_conflict=conflict),
    )


def _retarget(manager: Manager, db: Session, task: TaskRow) -> bool:
    """Point the Task's pull request at the base branch; on failure, say so.

    Return whether it is done. The merge that led here is already recorded, so
    Retry redoes only this.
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

    Reopening comes first: a restack waits while the pull request is closed.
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
    the base branch, which drops the abandoned Task's work. Re-plan does that,
    then plans the Task again with guidance naming the abandoned Task. Abandon
    is left to the caller.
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
                "Task was built on its branch and is now on the base branch "
                "without that work; plan it again without relying on it."
            )
        ),
    )
