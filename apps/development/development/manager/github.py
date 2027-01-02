"""Reactions to GitHub: PR comments, merges and closes; requesting a merge or close."""

import logging
from typing import TYPE_CHECKING, cast

from sqlalchemy import select

from core.inbox import NoteRow, task_name
from core.policy import meets
from core.sources import (
    ItemArrived,
    ItemBatch,
    ItemRow,
    ItemsMarkHandledRequested,
    record_items,
)
from core.tools.github import (
    GitHubError,
    PrApprovalDropRequested,
    PrCloseFailed,
    PrCloseRequested,
    PrMergeRequested,
    RemoteCheck,
    Touched,
    approved_head,
    touches,
)
from core.work import (
    ProjectRow,
    SessionRow,
    StepRow,
    TaskCompleteRequested,
    TaskRow,
)
from development import base_checks
from development.forks import (
    ANSWERABLE_KINDS,
    CHECK_KINDS,
    COMMENT_KINDS,
    done_fact_id,
    unhandled_item_ids,
)
from development.manager import ask, schedule, stack
from development.manager.notes import (
    GO_TO_MERGE,
    checks_failing_note,
    closed_with_base_note,
    github_failure_note,
    info_note,
    restart_note,
)
from development.models import DevProjectRow, DevTaskRow, project_id_of
from development.outcomes import Finding, ValidateOutcome
from development.pr_items import APP, read_pr
from development.steps import CheckRef, CommentRef, RebaseConflict, StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactRow
    from development.manager.manager import Manager

logger = logging.getLogger(__name__)

STARTED_TASK_STATES = ("active", "blocked")
COMMENTS_ARRIVED = "PR comments arrived"
PR_CLOSED = "PR closed on GitHub"
AWAITING_CHECKS = "awaiting checks"
AWAITING_BASE_MERGE = "awaiting base merge"
CHECKS_FAILING = "checks failing"
GITHUB_FAILED = "GitHub failed"


# Executes a Task may be given for comments before the Manager judges them.
COMMENT_RUNS = 5


def project_repo(db: Session, project_id: int | None) -> str:
    """Return the repository a Project changes."""
    return db.get_one(DevProjectRow, project_id).repo


def repo_of(db: Session, task: TaskRow) -> str:
    """Return the repository a Task's Project changes."""
    return project_repo(db, task.project_id)


def pr_number(db: Session, task: TaskRow) -> int:
    """Return the number of the Task's PR."""
    number = db.get_one(DevTaskRow, task.id).pr_number
    if number is None:
        msg = f"task {task.id} has no PR"
        raise ValueError(msg)
    return number


def _touches(manager: Manager, repo: str, number: int) -> Touched:
    """Return what the PR's files touch."""
    files = manager.services.github.pr_files(repo, number)
    return touches(repo, manager.services.config.core_repo, files)


def newest_step(db: Session, task: TaskRow, *kinds: str) -> StepRow | None:
    """Return the Task's latest Step of `kinds`, or of any kind when none is given."""
    query = select(StepRow).where(StepRow.task_id == task.id)
    if kinds:
        query = query.where(StepRow.kind.in_(kinds))
    return db.scalars(query.order_by(StepRow.id.desc())).first()


def latest_step(db: Session, task: TaskRow, kind: str) -> StepRow:
    """Return the Task's latest Step of `kind`."""
    step = newest_step(db, task, kind)
    if step is None:
        msg = f"task {task.id} has no {kind} Step"
        raise ValueError(msg)
    return step


def _stop_awaiting_checks(manager: Manager, db: Session, task: TaskRow) -> None:
    """Unblock the Task if it waits for its PR's checks, its base or a green one."""
    if task.state == "blocked" and task.blocked_reason in {
        AWAITING_CHECKS,
        AWAITING_BASE_MERGE,
        schedule.BASE_RED,
    }:
        manager.unblock_if_blocked(db, task.id)


def _wait_on_world(manager: Manager, db: Session, task: TaskRow, reason: str) -> None:
    """Block the Task on the world for `reason`, unless it already is."""
    if task.blocked_reason != reason:
        manager.block(db, task, reason, on="world")


def request_merge(
    manager: Manager, db: Session, task: TaskRow, validate: StepRow
) -> None:
    """Request the PR's merge once its checks pass; Core holds it at its gate.

    Every check run on the PR's head commit must have passed; a PR with none
    has nothing to wait for, unless the Task already waits for them: a commit just
    pushed has none until GitHub starts them. While a check is pending the Task is
    blocked on the world, `AWAITING_CHECKS`, and each check result the poll reads
    asks again (`item_arrived`). A failing check goes back to execute
    (`_checks_failed`), so a red PR never reaches the owner's merge Note.

    Execute opens the PR as a draft, so "under machine review" is visible on
    GitHub and the owner can ignore it until it is theirs to read. Marking it
    ready is the Manager's act at the merge gate, and it happens before the
    Note, so the owner never reads a Note about a draft.

    If GitHub fails, reading the checks, marking the PR ready or reading its
    files (in Core's check of the Request, which runs before anything is
    logged), the Task blocks on a Decide Note whose Retry reruns `validate`.

    A PR must target the Project's base branch to merge: one still built on
    another Task's branch is never merged into it. The Task is then blocked on
    the world, `AWAITING_BASE_MERGE`, and no Request is made; the rebase after
    the Task beneath merges asks again (`stack.restack`). Both GitHub's base and our
    record must say so: a stale record cannot merge into a Task branch, and a PR
    that targets the base branch early cannot take the Task beneath along. If the
    Task beneath has merged and the rebase had to wait then, it is done here first.

    A closed PR blocks the Task: its item, read by the poll, says what follows.

    While the base branch is red only a merge the owner already approved is
    requested (`_request_while_red`).

    A branch that is behind its base is rebased onto it first (`_brought_to_base`):
    checks that passed on the old base say nothing of the two together.
    """
    if stack.settled_by_restack(manager, db, task):
        return
    repo = repo_of(db, task)
    number = pr_number(db, task)
    try:
        if _not_mergeable_yet(manager, db, task, repo, number):
            return
        if base_checks.base_is_red(db, task.project_id):
            _request_while_red(manager, db, task, validate)
            return
        if _brought_to_base(manager, db, task, repo, number):
            return
        checks = manager.services.github.pr_checks(repo, number)
        failing = [check for check in checks if check.state == "fail"]
        if failing:
            _checks_failed(manager, db, task, failing)
            return
        if _checks_outstanding(task, checks):
            _wait_on_world(manager, db, task, AWAITING_CHECKS)
            return
        _submit_merge(manager, db, task, validate)
    except GitHubError as error:
        _block_on_github(manager, db, task, validate, error)


def _block_on_github(
    manager: Manager, db: Session, task: TaskRow, validate: StepRow, error: GitHubError
) -> None:
    """Block the Task on a Decide Note whose Retry reruns `validate`."""
    manager.block(db, task, GITHUB_FAILED)
    manager.note(db, github_failure_note(task, validate.id, str(error)))


def _checks_outstanding(task: TaskRow, checks: list[RemoteCheck]) -> bool:
    """Whether checks are still to end.

    A commit just pushed has none until GitHub starts them, so none counts as
    outstanding for a Task that already waits for them.
    """
    starting = not checks and task.blocked_reason == AWAITING_CHECKS
    return starting or any(check.state == "pending" for check in checks)


def _submit_merge(
    manager: Manager, db: Session, task: TaskRow, validate: StepRow
) -> None:
    """Mark the PR ready and request its merge, which Core holds at its gate."""
    outcome = ValidateOutcome.model_validate(validate.result)
    repo = repo_of(db, task)
    number = pr_number(db, task)
    _stop_awaiting_checks(manager, db, task)
    manager.services.github.pr_ready(repo, number)
    manager.submit(
        db,
        PrMergeRequested(
            repo=repo,
            pr_number=number,
            summary=outcome.summary,
            findings=[finding.as_line() for finding in outcome.findings],
        ),
        project_id=task.project_id,
        task_id=task.id,
        step_id=validate.id,
    )


def _request_while_red(
    manager: Manager, db: Session, task: TaskRow, validate: StepRow
) -> None:
    """Request only a merge the owner already approved; else wait for green.

    The branch is not rebased onto the red base. An approval whose commit fails a
    check is given up, so that the owner is asked again after green.
    """
    repo = repo_of(db, task)
    number = pr_number(db, task)
    head = approved_head(db, repo, number)
    if head is None or head != manager.services.github.pr_view(repo, number).head_sha:
        _wait_on_world(manager, db, task, schedule.BASE_RED)
        return
    checks = manager.services.github.commit_checks(repo, head)
    if any(check.state == "fail" for check in checks):
        manager.submit(
            db,
            PrApprovalDropRequested(repo=repo, pr_number=number),
            project_id=task.project_id,
            task_id=task.id,
        )
        _wait_on_world(manager, db, task, schedule.BASE_RED)
    elif _checks_outstanding(task, checks):
        _wait_on_world(manager, db, task, AWAITING_CHECKS)
    elif checks:
        _submit_merge(manager, db, task, validate)
    else:
        _wait_on_world(manager, db, task, schedule.BASE_RED)


def _not_mergeable_yet(
    manager: Manager, db: Session, task: TaskRow, repo: str, number: int
) -> bool:
    """Block a Task whose PR is closed or is still stacked; return whether it is."""
    pr = manager.services.github.pr_view(repo, number)
    if pr.state == "closed":
        if task.blocked_reason != PR_CLOSED:
            manager.block(db, task, PR_CLOSED)
        return True
    if (
        pr.base_ref != db.get_one(DevProjectRow, task.project_id).base_branch
        or db.get_one(DevTaskRow, task.id).base_task_id is not None
    ):
        _wait_on_world(manager, db, task, AWAITING_BASE_MERGE)
        return True
    return False


def _brought_to_base(
    manager: Manager, db: Session, task: TaskRow, repo: str, number: int
) -> bool:
    """Rebase the PR's branch onto its base if the base moved; return whether to stop.

    The push starts new checks, so the Task waits for them as for any pending
    check: their results ask for the merge again. A repository that runs no
    checks sends none, so such a Task waits until Retry or a comment wakes it.
    A conflict with the base goes to execute, told the files, as a stacked
    Task's does; execute resolves it, pushes, and the Task is validated again.
    """
    base = db.get_one(DevProjectRow, task.project_id).base_branch
    update = manager.services.github.pr_update_branch(repo, number)
    if update.conflicts:
        _stop_awaiting_checks(manager, db, task)
        conflict = RebaseConflict(
            onto=base, old_base_sha=update.old_base_sha, files=update.conflicts
        )
        manager.start_step(
            db,
            "execute",
            project_id_of(task),
            task.id,
            StepInput(rebase_conflict=conflict),
        )
        return True
    if not update.updated:
        return False
    _wait_on_world(manager, db, task, AWAITING_CHECKS)
    return True


def _checks_failed(
    manager: Manager, db: Session, task: TaskRow, failing: list[RemoteCheck]
) -> None:
    """Send failing checks to execute, or to the owner once execute answered them.

    The poll may not have read a failure yet, so the PR is read first. A check
    whose item is already handled still fails after execute answered it, so the
    Task blocks on a Decide Note rather than loop.
    """
    _stop_awaiting_checks(manager, db, task)
    ingest_pr_comments(manager, db, task)
    if handle_items(manager, db, task):
        return
    manager.block(db, task, CHECKS_FAILING)
    execute = latest_step(db, task, "execute")
    manager.note(db, checks_failing_note(task, execute.id, failing))


def ingest_pr_comments(manager: Manager, db: Session, task: TaskRow) -> None:
    """Record the comments and checks now on the Task's PR that the poll has not read.

    Only the kinds execute answers are recorded: a merge or close is left to the poll. A
    GitHub failure is logged and ignored; the poll catches the comments later.
    """
    repo = repo_of(db, task)
    number = pr_number(db, task)
    try:
        items = read_pr(manager.services.github, repo, number)
    except GitHubError:
        logger.exception("reading %s#%d failed; the poll will ingest it", repo, number)
        return
    comments = [item for item in items if item.kind in ANSWERABLE_KINDS]
    batch = ItemBatch(
        app=APP, project_id=task.project_id, task_id=task.id, items=comments
    )
    record_items(db, [("github", batch)])


def _unhandled_items(db: Session, task: TaskRow) -> list[ItemRow]:
    """Return the Task's unhandled items that can be acted on now.

    A failing check or a conflict waits while the base branch is red, as it was
    judged against a broken base.
    """
    red = base_checks.base_is_red(db, task.project_id)
    kinds = COMMENT_KINDS if red else ANSWERABLE_KINDS
    return [
        db.get_one(ItemRow, item_id)
        for item_id in unhandled_item_ids(db, task.id, kinds)
    ]


def trusted_item_ids(db: Session, task: TaskRow) -> list[int]:
    """Return the items execute may be given without anyone judging them first.

    They are the checks and conflicts, and the comments and reviews whose
    originator is at least Trusted, whatever the app's trust threshold.
    """
    return [
        item.id
        for item in _unhandled_items(db, task)
        if item.kind in CHECK_KINDS or meets(item.trust_level, "trusted")
    ]


def _check_ref(item: ItemRow) -> CheckRef:
    """Return the failing check or conflict `item` for an execute Step's input."""
    if item.kind == "pr_conflict":
        return CheckRef(
            item_id=str(item.id),
            kind="pr_conflict",
            name="merge conflict",
            url=item.url,
            output=item.body,
        )
    head, _, output = item.body.partition("\n\n")
    return CheckRef(
        item_id=str(item.id),
        kind="check_failed",
        name=head.removesuffix(" failed."),
        url=item.url,
        output=output,
    )


def start_execute(  # noqa: PLR0913
    manager: Manager,
    db: Session,
    task: TaskRow,
    feedback: str | None = None,
    *,
    item_ids: list[int] | None = None,
    guidance: str | None = None,
    findings: list[Finding] | None = None,
) -> None:
    """Start execute with the owner's feedback and the Task's unhandled items.

    The comments and the failing checks are marked handled. With `item_ids`
    only those items go to execute, and only they are marked handled.
    """
    items = [
        item
        for item in _unhandled_items(db, task)
        if item_ids is None or item.id in item_ids
    ]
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
        if item.kind in COMMENT_KINDS
    ]
    checks = [_check_ref(item) for item in items if item.kind in CHECK_KINDS]
    manager.start_step(
        db,
        "execute",
        project_id_of(task),
        task.id,
        StepInput(
            feedback=feedback,
            comments=comments,
            checks=checks,
            guidance=guidance,
            findings=findings or [],
        ),
    )
    if items:
        mark_handled(manager, db, task, [item.id for item in items])


def mark_handled(
    manager: Manager, db: Session, task: TaskRow, item_ids: list[int]
) -> None:
    """Mark the Task's items handled."""
    manager.submit(
        db,
        ItemsMarkHandledRequested(item_ids=item_ids),
        project_id=task.project_id,
        task_id=task.id,
    )


def running(db: Session, task: TaskRow) -> bool:
    """Whether a Step of the Task is pending or active."""
    return (
        db.scalars(
            select(StepRow.id).where(
                StepRow.task_id == task.id,
                StepRow.state.in_(("pending", "active")),
            )
        ).first()
        is not None
    )


def _comment_runs(db: Session, task: TaskRow) -> int:
    """Return how many execute Steps of the Task were given comments."""
    steps = db.scalars(
        select(StepRow).where(StepRow.task_id == task.id, StepRow.kind == "execute")
    )
    return sum(bool(StepInput.from_json(s.input).comments) for s in steps)


def handle_items(manager: Manager, db: Session, task: TaskRow) -> bool:
    """Act on the Task's unhandled items; return whether there were any.

    Failing checks, conflicts and Trusted comments and reviews go to execute at
    once, which judges each. The rest are for the Manager: one question asked
    about them all, and the Task, if it has nothing else running, waits blocked
    for the answer. After `COMMENT_RUNS` executes for comments, all comments go
    to the Manager, so that a reply read as a new comment cannot loop.
    """
    items = _unhandled_items(db, task)
    if not items:
        return False
    if _comment_runs(db, task) < COMMENT_RUNS:
        direct = trusted_item_ids(db, task)
    else:
        direct = [item.id for item in items if item.kind in CHECK_KINDS]
    comments = [item.id for item in items if item.id not in direct]
    if direct:
        start_execute(manager, db, task, item_ids=direct)
    if comments:
        if task.state == "active" and not running(db, task):
            manager.block(db, task, ask.AWAITING_MANAGER)
        manager.ask(db, project_id_of(task), task.id, "comments", comments[-1])
    return True


def _chose_merge(db: Session, task: TaskRow, validate: StepRow) -> bool:
    """Whether the owner chose to merge when asked what follows `validate` failing."""
    question = done_fact_id(db, validate)
    notes = db.scalars(
        select(NoteRow).where(NoteRow.task_id == task.id, NoteRow.state == "answered")
    )
    for note in notes:
        if note.answer is None or note.answer.get("response") != GO_TO_MERGE.id:
            continue
        asked = db.get_one(StepRow, int(note.provenance["manage_step_id"]))
        if StepInput.from_json(asked.input).trigger_fact_id == question:
            return True
    return False


def _led_to_merge(db: Session, task: TaskRow) -> bool:
    """Whether the Task's latest Step is a validate that took it to its merge.

    That is one that passed, or one that failed and the owner then chose to merge.
    """
    step = newest_step(db, task)
    if step is None or step.kind != "validate" or step.state != "done":
        return False
    verdict = ValidateOutcome.model_validate(step.result).verdict
    return verdict == "pass" or (verdict == "fail" and _chose_merge(db, task, step))


def go_on_after_dismissal(manager: Manager, db: Session, task: TaskRow) -> None:
    """Go on with a Task whose comments were dismissed, unless something else holds it.

    A Task blocked for another reason stays blocked, and one with a Step to run goes
    on with that. What is left unhandled is acted on (`handle_items`); with nothing
    left, the merge is requested. With no comment left, a restack still owed comes
    first, as in `resume_merge`. With one left, it waits for the new question about
    it.

    The merge is requested only where the latest validate led there (`_led_to_merge`).
    Otherwise another question about the Task is open, and the Task stays blocked.
    """
    task = db.get_one(TaskRow, task.id)
    if task.blocked_reason not in {None, ask.AWAITING_MANAGER}:
        return
    step_to_run = running(db, task)
    if not (step_to_run or _unhandled_items(db, task) or _led_to_merge(db, task)):
        return
    manager.unblock_if_blocked(db, task.id)
    if step_to_run:
        return
    comments_left = unhandled_item_ids(db, task.id, COMMENT_KINDS)
    if not comments_left and stack.settled_by_restack(manager, db, task):
        return
    if not handle_items(manager, db, task):
        request_merge(manager, db, task, latest_step(db, task, "validate"))


def resume_merge(manager: Manager, db: Session, task: TaskRow) -> None:
    """Go on with a Task whose PR is open again: its items first, else its merge.

    A restack still owed comes before both: execute may rebase the branch itself,
    and the recorded base could not be found in its history after that. A Task with
    a Step to run, as after a re-plan, goes on with that Step instead.

    Any other Task blocked on its closed PR was at its merge, so its latest validate
    already led there, whatever the verdict: the owner may have chosen to merge.
    """
    manager.unblock_if_blocked(db, task.id)
    if running(db, task) or stack.settled_by_restack(manager, db, task):
        return
    if not handle_items(manager, db, task):
        request_merge(manager, db, task, latest_step(db, task, "validate"))


def block_on_closed_pr(manager: Manager, db: Session, task: TaskRow) -> None:
    """Block a Task that waits at its merge on its closed PR.

    Any other Task is stopped when it gets there (`request_merge`).
    """
    if task.blocked_reason in {*schedule.MERGE_REASONS, AWAITING_BASE_MERGE}:
        manager.block(db, task, PR_CLOSED)


def _withdraw_held_merge(
    manager: Manager, db: Session, task: TaskRow, reason: str
) -> bool:
    """Withdraw the Task's held merge Request and clear its Note; return if any."""
    held = manager.withdraw_held(
        db, reason, task_id=task.id, request_type=PrMergeRequested.__name__
    )
    for request in held:
        # No Note yet: the Manager has not read the Request's RequestHeld Fact,
        # and will ignore it once it finds the Request withdrawn.
        if request.note_id is not None:
            manager.clear_note(db, request.note_id, reason)
    return bool(held)


def _still_failing(manager: Manager, db: Session, task: TaskRow) -> bool:
    """Whether the Task's open PR fails a check or conflicts with its base."""
    repo = repo_of(db, task)
    pr = manager.services.github.pr_view(repo, pr_number(db, task))
    if pr.state != "open":
        return False
    return pr.mergeable == "conflicting" or any(
        check.state == "fail"
        for check in manager.services.github.commit_checks(repo, pr.head_sha)
    )


def settle_waited_failures(manager: Manager, db: Session, task: TaskRow) -> None:
    """Deal with the failures a Task's PR collected while its base was red.

    They were judged against a broken base, so they are dropped. An open merge
    Note is the exception: approving it reads no check of a branch level with its
    base. If its PR still fails or conflicts, the merge is withdrawn and the
    failures go to execute. It is withdrawn too if GitHub cannot say, and the
    Task blocks on a Decide Note whose Retry reruns validate.
    """
    waited = unhandled_item_ids(db, task.id, CHECK_KINDS)
    if not waited:
        return
    if task.blocked_reason in schedule.GATE_REASONS:
        try:
            failing = _still_failing(manager, db, task)
        except GitHubError as error:
            _withdraw_held_merge(manager, db, task, GITHUB_FAILED)
            validate = latest_step(db, task, "validate")
            _block_on_github(manager, db, task, validate, error)
            return
        if failing and _withdraw_held_merge(manager, db, task, CHECKS_FAILING):
            manager.unblock_if_blocked(db, task.id)
            handle_items(manager, db, task)
            return
    mark_handled(manager, db, task, waited)


def _comment_arrived(manager: Manager, db: Session, task: TaskRow) -> None:
    """Take the PR back from its merge gate or its checks, and execute the comments.

    Comments wait while a Step of the Task is pending or active, or while the
    Task is blocked for another reason; they are picked up before the next merge.
    An execute started while another Step of the Project runs waits its turn in
    the Session runner.
    """
    if _withdraw_held_merge(manager, db, task, COMMENTS_ARRIVED):
        manager.unblock_if_blocked(db, task.id)
    _stop_awaiting_checks(manager, db, task)
    if not running(db, task) and task.state == "active":
        handle_items(manager, db, task)


def complete_merged(
    manager: Manager, db: Session, task: TaskRow, number: int, *, touched_core: bool
) -> None:
    """Complete a Task whose PR merged; report it, and offer a restart for Core.

    A Task the owner abandoned while its merge was in flight stays abandoned,
    but the PR did merge, so the Notes are still raised.
    """
    if task.state not in schedule.CLOSED_TASK_STATES:
        manager.submit(
            db,
            TaskCompleteRequested(task_id=task.id),
            project_id=task.project_id,
            task_id=task.id,
        )
    manager.note(
        db,
        info_note(
            f"Merged: {task.title}",
            f"PR #{number} was merged.",
            project_id=task.project_id,
            task_id=task.id,
        ),
    )
    stack.restack_above(manager, db, task)
    if touched_core:
        manager.note(db, restart_note(task, _running_sessions(db)))


def _running_sessions(db: Session) -> list[str]:
    """Describe each running Session, of any app, by its Step and Task or Project."""
    steps = db.scalars(
        select(StepRow)
        .join(SessionRow, SessionRow.step_id == StepRow.id)
        .where(SessionRow.state == "running")
        .order_by(SessionRow.id)
    )
    described = []
    for step in steps:
        if step.task_id is not None:
            task = db.get_one(TaskRow, step.task_id)
            subject = task_name(task.title, task.id)
        else:
            # `StepStartRequested` requires a project_id or a task_id.
            project_id = cast("int", step.project_id)
            subject = db.get_one(ProjectRow, project_id).title
        described.append(f"the {step.kind} Step of {subject}")
    return described


def _pr_merged(manager: Manager, db: Session, task: TaskRow) -> None:
    """Complete a Task whose PR the owner merged on GitHub, as a Core merge would.

    If GitHub fails reading the PR's files, a PR in Core's repo is taken to
    have touched Core, so the owner is offered a restart.
    """
    _withdraw_held_merge(manager, db, task, "PR merged on GitHub")
    repo = repo_of(db, task)
    number = pr_number(db, task)
    try:
        touched_core = _touches(manager, repo, number).core
    except GitHubError:
        logger.exception("reading the files of %s#%d failed", repo, number)
        touched_core = repo == manager.services.config.core_repo
    complete_merged(manager, db, task, number, touched_core=touched_core)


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


def _pr_closed_with_base(manager: Manager, db: Session, task: TaskRow) -> None:
    """Ask the owner about a PR GitHub closed because its base branch was deleted.

    A Task at its merge is taken back from it and blocked.
    """
    _withdraw_held_merge(manager, db, task, PR_CLOSED)
    block_on_closed_pr(manager, db, task)
    manager.note(db, closed_with_base_note(task, pr_number(db, task)))


def close_open_pr(manager: Manager, db: Session, task: TaskRow) -> None:
    """Close the Task's PR on GitHub if it is open there."""
    dev_task = db.get_one(DevTaskRow, task.id)
    if dev_task.pr_state != "open":
        return
    manager.submit(
        db,
        PrCloseRequested(repo=repo_of(db, task), pr_number=pr_number(db, task)),
        project_id=task.project_id,
        task_id=task.id,
    )


def close_failed(
    manager: Manager, db: Session, fact: FactRow, failed: PrCloseFailed
) -> None:
    """Tell the owner a PR of an abandoned Task is still open on GitHub."""
    manager.note(
        db,
        info_note(
            f"Closing PR #{failed.pr_number} failed",
            f"Closing {failed.repo}#{failed.pr_number} on GitHub failed:\n\n"
            f"{failed.error}\n\nClose it on GitHub.",
            project_id=fact.project_id,
            task_id=fact.task_id,
        ),
    )


def _check_ended(manager: Manager, db: Session, task: TaskRow) -> None:
    """Ask for the merge again if the Task waits for its checks."""
    if task.state == "blocked" and task.blocked_reason == AWAITING_CHECKS:
        request_merge(manager, db, task, latest_step(db, task, "validate"))


def item_arrived(
    manager: Manager, db: Session, fact: FactRow, item: ItemArrived
) -> None:
    """React to an unhandled item on a started Task's PR."""
    if item.task_id is None:
        msg = f"item {fact.id} names no Task"
        raise ValueError(msg)
    task = db.get_one(TaskRow, item.task_id)
    if item.handled or task.state not in STARTED_TASK_STATES:
        return
    match item.kind:
        case "pr_merged":
            _pr_merged(manager, db, task)
        case "pr_closed":
            _pr_closed(manager, db, task)
        case "pr_closed_with_base":
            _pr_closed_with_base(manager, db, task)
        case "check_passed" | "check_failed" | "pr_conflict" if (
            task.blocked_reason == PR_CLOSED
        ):
            # These are read only from an open PR, so it was reopened on GitHub.
            resume_merge(manager, db, task)
        case "check_passed":
            _check_ended(manager, db, task)
        case "check_failed" | "pr_conflict" if db.get_one(ItemRow, fact.id).handled:
            return  # dealt with already, or dropped as the base turned green
        case "check_failed" | "pr_conflict" if base_checks.base_is_red(
            db, task.project_id
        ):
            # It stays unhandled until the base is green again.
            _check_ended(manager, db, task)
        case _:
            _comment_arrived(manager, db, task)
