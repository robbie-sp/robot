"""Reactions along a Task's flow: plan, execute, validate, merge, done."""

from typing import TYPE_CHECKING

from pydantic import JsonValue  # noqa: TC002 (annotation of a runtime signature)
from sqlalchemy import select

from core.history import FactRow
from core.inbox import NoteRow
from core.tools.github import GitHubError
from core.work import (
    Advance,
    Judgement,
    Rerun,
    Settled,
    StepRow,
    TaskAbandoned,
    TaskAbandonRequested,
    TaskCompleted,
    TaskRow,
)
from development.forks import done_fact_id
from development.manager import ask, github, schedule, stack
from development.manager.notes import github_failure_note, rebased_unchecked_note
from development.manager.projects import start_project_plan
from development.manager.schedule import AWAITING_ANSWER_KINDS
from development.models import DevTaskRow, project_id_of
from development.outcomes import (
    SpikeOutcome,
    StepSpikes,
    ValidateOutcome,
)
from development.steps import (
    CommentRef,
    RebaseConflict,
    SpikeAsk,
    SpikeResult,
    StepInput,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import PrMergeAwaitingChecks, PrMerged, PrMergeFailed
    from development.manager.manager import Manager

TASK_COMPLETED = "Task completed"
TASK_ABANDONED = "Task abandoned"


def _task_plan_done() -> Judgement:
    """Go on to the gate: the Step's document was staged when it finished."""
    return Advance(StepInput().to_json())


def owner_steer(db: Session, task: TaskRow, *, after_step_id: int | None) -> list[str]:
    """Return the owner's replies to the Task's Steer Notes after that Step.

    A Steer Note does not stop its Step, so its answer cannot rerun it. It
    reaches the Task's later Steps instead, as owner direction. `after_step_id`
    is the passing validate Step that closed the window, or None for all of
    them.
    """
    notes = db.scalars(
        select(NoteRow)
        .where(
            NoteRow.task_id == task.id,
            NoteRow.kind == "question",
            NoteRow.state == "answered",
        )
        .order_by(NoteRow.id)
    )
    return [
        note.answer["text"]
        for note in notes
        if note.provenance.get("steer") == "flag"
        and (after_step_id is None or int(note.provenance["step_id"]) > after_step_id)
        and note.answer is not None
        and note.answer.get("text")
    ]


def owner_direction(db: Session, task: TaskRow) -> StepInput:
    """Return the owner's feedback, comments and steer the Task has not closed.

    Only Steps after the latest passing validate count: a pass closes the
    window, since the owner's earlier words were judged by it. Findings,
    `merge_error`, `guidance` and `qa` are not the owner's direction.
    """
    steps = list(
        db.scalars(
            select(StepRow).where(StepRow.task_id == task.id).order_by(StepRow.id)
        )
    )
    start = 0
    closed_at: int | None = None
    for i, step in enumerate(steps):
        if (
            step.kind == "validate"
            and step.state == "done"
            and (step.result or {}).get("verdict") == "pass"
        ):
            start = i + 1
            closed_at = step.id
    feedback: list[str] = []
    comments: dict[str, CommentRef] = {}
    for step in steps[start:]:
        if step.kind != "execute":
            continue
        inp = StepInput.from_json(step.input)
        if inp.feedback:
            feedback.append(inp.feedback)
        for comment in inp.comments:
            comments.setdefault(comment.item_id, comment)
    return StepInput(
        feedback="\n\n".join(feedback) or None,
        comments=list(comments.values()),
        owner_steer=owner_steer(db, task, after_step_id=closed_at),
    )


def _validate_done(
    manager: Manager,
    db: Session,
    step: StepRow,
    task: TaskRow,
    result: dict[str, JsonValue],
) -> Judgement:
    """Rerun execute on a failed verdict; else address items, else merge.

    `validate_failures` already counts this Step's verdict, so execute reruns
    at most `validate_max_rounds` times in a row. A failed verdict after that is
    a fork: the Task waits, blocked, for the Manager's recommendation.
    """
    outcome = ValidateOutcome.model_validate(result)
    rounds = manager.config.validate_max_rounds
    failures = db.get_one(DevTaskRow, task.id).validate_failures
    if outcome.verdict == "fail":
        if failures <= rounds:
            return Rerun("execute", StepInput(findings=outcome.findings).to_json())
        manager.block(db, task, ask.AWAITING_MANAGER)
        manager.ask(db, project_id_of(task), task.id, "rounds", done_fact_id(db, step))
        return Settled()
    if not github.handle_items(manager, db, task):
        github.request_merge(manager, db, task, step)
    return Settled()


def start_spike(manager: Manager, db: Session, asker: StepRow, index: int) -> None:
    """Start a spike Step for the `index`th question `asker` asked."""
    question = StepSpikes.model_validate(asker.result).spikes[index]
    manager.start_step(
        db,
        "spike",
        project_id_of(asker),
        asker.task_id,
        StepInput(spike=SpikeAsk(question=question, asked_by=asker.id)),
    )


def _spike_done(db: Session, step: StepRow) -> Judgement:
    """Start the asker's next spike, or rerun the asker once every one is done."""
    ask = StepInput.from_json(step.input).spike
    asker = None if ask is None else db.get(StepRow, ask.asked_by)
    if ask is None or asker is None:
        msg = f"spike Step {step.id} names no asking Step"
        raise ValueError(msg)
    questions = StepSpikes.model_validate(asker.result).spikes
    done: dict[str, StepRow] = {}
    for spike in db.scalars(
        select(StepRow)
        .where(
            StepRow.task_id == step.task_id,
            StepRow.kind == "spike",
            StepRow.state == "done",
        )
        .order_by(StepRow.id)
    ):
        spiked = StepInput.from_json(spike.input).spike
        if spiked is not None and spiked.asked_by == asker.id:
            done[spiked.question] = spike
    for question in questions:
        if question not in done:
            return Rerun(
                "spike",
                StepInput(
                    spike=SpikeAsk(question=question, asked_by=asker.id)
                ).to_json(),
            )
    results = []
    for question in questions:
        outcome = SpikeOutcome.model_validate(done[question].result)
        results.append(
            SpikeResult(
                question=question,
                answered=bool(outcome.answered),
                conclusion=outcome.conclusion or "",
                evidence=outcome.evidence,
            )
        )
    inp = StepInput.from_json(asker.input)
    rerun = inp.model_copy(update={"spike_results": [*inp.spike_results, *results]})
    return Rerun(asker.kind, rerun.to_json())


def judge(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> Judgement:
    """Judge what a done Task Step's outcome leads to; Core sequences the Steps."""
    task = db.get_one(TaskRow, step.task_id)
    if stack.beneath_closed(db, task) and stack.restack(manager, db, task) in {
        "conflict",
        "failed",
    }:
        return Settled()
    if step.kind == "execute":
        stack.restack_above(manager, db, task)
    if step.kind == "validate":
        return _validate_done(manager, db, step, task, result)
    if step.kind in {"design", "plan"}:
        return _task_plan_done()
    if step.kind == "spike":
        return _spike_done(db, step)
    if step.kind == "execute":
        return Advance(owner_direction(db, task).to_json())
    msg = f"unknown Step kind {step.kind!r}"
    raise ValueError(msg)


def _replan_if_ready(manager: Manager, db: Session, project_id: int) -> None:
    """Revisit the plan if any Task is Ready; the Project's end is `pump`'s."""
    if schedule.ready_tasks_remain(db, project_id):
        start_project_plan(manager, db, project_id)


def pr_merged(manager: Manager, db: Session, fact: FactRow, merged: PrMerged) -> None:
    """Complete the Task whose PR Core merged."""
    task = db.get_one(TaskRow, fact.task_id)
    github.complete_merged(
        manager, db, task, merged.pr_number, touched_core=merged.touched_core
    )


def task_completed(
    manager: Manager, db: Session, fact: FactRow, completed: TaskCompleted
) -> None:
    """Tidy up, then revisit the plan if a Task is Ready.

    Only the Task's review, steer and decide Notes raised before it completed
    are cleared: the "Merged" and restart Notes raised with its completion, and
    Info Notes such as the act_and_report "Merging" Note, stay open.
    """
    task = db.get_one(TaskRow, completed.task_id)
    manager.withdraw_held(db, TASK_COMPLETED, task_id=task.id)
    manager.clear_open_notes(
        db,
        TASK_COMPLETED,
        project_id=project_id_of(task),
        task_id=task.id,
        raised_before=fact.id,
        kinds=("review", *AWAITING_ANSWER_KINDS),
    )
    _replan_if_ready(manager, db, project_id_of(task))


def merge_failed(
    manager: Manager, db: Session, fact: FactRow, failed: PrMergeFailed
) -> None:
    """Execute again after a failed merge, with the error or the conflicting files."""
    task = db.get_one(TaskRow, fact.task_id)
    manager.unblock_if_blocked(db, task.id)
    inp = (
        StepInput(merge_error=failed.error)
        if failed.conflict is None
        else StepInput(
            rebase_conflict=RebaseConflict.model_validate(failed.conflict.model_dump())
        )
    )
    manager.start_step(db, "execute", project_id_of(task), task.id, inp)


def merge_awaiting_checks(
    manager: Manager, db: Session, fact: FactRow, waiting: PrMergeAwaitingChecks
) -> None:
    """Wait for the checks of a branch Core rebased on its way to merging it.

    Their results ask for the merge again (`github.item_arrived`); Core knows it as
    approved. The push moved the branch under any Task above, which follows it.

    If GitHub has no check of the commit the rebase replaced, none is expected of the
    new one and nothing would end the wait. The merge is then asked for at once: no
    approval covers the new commit, so the owner sees it again. If GitHub will not
    say, the Task waits and a Decide Note says so, whose Retry reruns validate.
    """
    task = db.get_one(TaskRow, fact.task_id)
    if task.state in schedule.CLOSED_TASK_STATES:
        return
    stack.restack_above(manager, db, task)
    validate = github.latest_step(db, task, "validate")
    try:
        checks = manager.services.github.commit_checks(
            waiting.repo, waiting.replaced_sha
        )
    except GitHubError as error:
        manager.block(db, task, github.AWAITING_CHECKS, on="world")
        manager.note(db, github_failure_note(task, validate.id, str(error)))
        return
    if checks:
        manager.block(db, task, github.AWAITING_CHECKS, on="world")
        return
    manager.note(db, rebased_unchecked_note(task, waiting.pr_number))
    github.request_merge(manager, db, task, validate)


def task_abandoned(
    manager: Manager, db: Session, fact: FactRow, abandoned: TaskAbandoned
) -> None:
    """Close the Task's open PR; tidy up; revisit the plan.

    Every abandonment closes the PR. Only a `TaskAbandonRequested` counts for
    the rest: Tasks abandoned by a plan change or with their Project are
    covered by those Facts' own reactions. Notes raised after the abandonment
    (such as "PR closed on GitHub") stay open.
    """
    task = db.get_one(TaskRow, abandoned.task_id)
    github.close_open_pr(manager, db, task)
    if db.get_one(FactRow, fact.request_id).type != TaskAbandonRequested.__name__:
        return
    stack.beneath_abandoned(manager, db, task, fact.id)
    manager.withdraw_held(db, TASK_ABANDONED, task_id=task.id)
    manager.clear_open_notes(
        db,
        TASK_ABANDONED,
        project_id=project_id_of(task),
        task_id=task.id,
        raised_before=fact.id,
    )
    _replan_if_ready(manager, db, project_id_of(task))
