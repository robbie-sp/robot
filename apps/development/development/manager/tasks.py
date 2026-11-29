"""Reactions along a Task's flow: plan, execute, validate, merge, done."""

from typing import TYPE_CHECKING

from pydantic import JsonValue  # noqa: TC002 (annotation of a runtime signature)
from sqlalchemy import select

from core.history import FactRow
from core.work import (
    ProjectCompleteRequested,
    ProjectRow,
    StepAccepted,
    StepAcceptRequested,
    StepRow,
    TaskAbandoned,
    TaskAbandonRequested,
    TaskCompleted,
    TaskRow,
)
from development.manager import github, schedule
from development.manager.notes import info_note
from development.manager.projects import start_project_plan
from development.manager.schedule import AWAITING_ANSWER_KINDS
from development.models import DevTaskRow, project_id_of
from development.outcomes import TaskPlanOutcome, ValidateOutcome
from development.steps import CommentRef, StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import PrMerged, PrMergeFailed
    from development.manager.manager import Manager

TASK_COMPLETED = "Task completed"
TASK_ABANDONED = "Task abandoned"


def _task_plan_done(
    manager: Manager,
    db: Session,
    step: StepRow,
    task: TaskRow,
    result: dict[str, JsonValue],
) -> None:
    outcome = TaskPlanOutcome.model_validate(result)
    if outcome.commit_sha is None or outcome.section_md is None:
        msg = f"done Task plan Step {step.id} lacks commit_sha or section_md"
        raise ValueError(msg)
    manager.submit(
        db,
        StepAcceptRequested(step_id=step.id, summary=outcome.summary),
        project_id=task.project_id,
        task_id=task.id,
        step_id=step.id,
    )


def owner_direction(db: Session, task: TaskRow) -> StepInput:
    """Return the owner's feedback and comments the Task's execute Steps answered.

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
    for i, step in enumerate(steps):
        if (
            step.kind == "validate"
            and step.state == "done"
            and (step.result or {}).get("verdict") == "pass"
        ):
            start = i + 1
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
        feedback="\n\n".join(feedback) or None, comments=list(comments.values())
    )


def _validate_done(
    manager: Manager,
    db: Session,
    step: StepRow,
    task: TaskRow,
    result: dict[str, JsonValue],
) -> None:
    """Rerun execute on a failed verdict; else address comments, else merge.

    `validate_failures` already counts this Step's verdict, so execute reruns
    at most `validate_max_rounds` times in a row.
    """
    outcome = ValidateOutcome.model_validate(result)
    rounds = manager.config.validate_max_rounds
    failures = db.get_one(DevTaskRow, task.id).validate_failures
    if outcome.verdict == "fail" and failures <= rounds:
        manager.start_step(
            db,
            "execute",
            project_id_of(task),
            task.id,
            StepInput(findings=outcome.findings),
        )
        return
    if github.execute_with_comments(manager, db, task):
        return
    github.request_merge(manager, db, task, step.id, outcome.summary, outcome.findings)


def task_step_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Take a Task's next move after one of its Steps finished."""
    task = db.get_one(TaskRow, step.task_id)
    match step.kind:
        case "plan":
            _task_plan_done(manager, db, step, task, result)
        case "execute":
            manager.start_step(
                db, "validate", project_id_of(task), task.id, owner_direction(db, task)
            )
        case "validate":
            _validate_done(manager, db, step, task, result)
        case kind:
            msg = f"unknown Step kind {kind!r}"
            raise ValueError(msg)


def step_accepted(
    manager: Manager, db: Session, _fact: FactRow, accepted: StepAccepted
) -> None:
    """Execute a Task whose plan Step was accepted."""
    task = db.get_one(TaskRow, db.get_one(StepRow, accepted.step_id).task_id)
    manager.start_step(db, "execute", project_id_of(task), task.id, StepInput())


def _complete_project(manager: Manager, db: Session, project_id: int) -> None:
    """Complete the Project and tell the owner."""
    project = db.get_one(ProjectRow, project_id)
    manager.submit(
        db, ProjectCompleteRequested(project_id=project.id), project_id=project.id
    )
    manager.note(
        db,
        info_note(
            f"Project complete: {project.title}",
            f"Every Task of {project.title!r} is done or abandoned.",
            project_id=project.id,
        ),
    )


def _complete_or_replan(manager: Manager, db: Session, project_id: int) -> None:
    """Complete the Project once no Task is open; else replan if any is Ready."""
    if schedule.no_open_tasks(db, project_id):
        _complete_project(manager, db, project_id)
    elif schedule.ready_tasks_remain(db, project_id):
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
    """Tidy up, then complete or revisit the Project.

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
    _complete_or_replan(manager, db, project_id_of(task))


def merge_failed(
    manager: Manager, db: Session, fact: FactRow, failed: PrMergeFailed
) -> None:
    """Execute again, with the error, after a failed merge."""
    task = db.get_one(TaskRow, fact.task_id)
    manager.unblock_if_blocked(db, task.id)
    manager.start_step(
        db, "execute", project_id_of(task), task.id, StepInput(merge_error=failed.error)
    )


def task_abandoned(
    manager: Manager, db: Session, fact: FactRow, abandoned: TaskAbandoned
) -> None:
    """Close the Task's open PR; tidy up; revisit the plan or complete the Project.

    Every abandonment closes the PR. Only a `TaskAbandonRequested` counts for
    the rest: Tasks abandoned by a plan change or with their Project are
    covered by those Facts' own reactions. Notes raised after the abandonment
    (such as "PR closed on GitHub") stay open.
    """
    task = db.get_one(TaskRow, abandoned.task_id)
    github.close_open_pr(manager, db, task)
    if db.get_one(FactRow, fact.request_id).type != TaskAbandonRequested.__name__:
        return
    manager.withdraw_held(db, TASK_ABANDONED, task_id=task.id)
    manager.clear_open_notes(
        db,
        TASK_ABANDONED,
        project_id=project_id_of(task),
        task_id=task.id,
        raised_before=fact.id,
    )
    _complete_or_replan(manager, db, project_id_of(task))
