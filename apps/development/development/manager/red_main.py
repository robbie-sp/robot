"""The Manager on a base branch turning red or green: its Notes, and the resuming.

What waits while the base is red is decided where it happens: the merge and the
failing checks in `github`, execute Steps in the app's `defers`. This module
reacts to the change itself, for every active Project on the branch.
"""

from typing import TYPE_CHECKING

from sqlalchemy import select

from core.work import StepRow, TaskRow
from development import base_checks
from development.forks import CHECK_KINDS, unhandled_item_ids
from development.manager import github, schedule
from development.manager.notes import base_green_note, base_red_note

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.sources import ItemArrived
    from core.work import ProjectRow
    from development.manager.manager import Manager


def base_changed(manager: Manager, db: Session, item: ItemArrived) -> None:
    """Say that the repository paused, or resume what waited for it.

    A green that a red has overtaken since resumes nothing.
    """
    change = base_checks.parse_change(item.external_id)
    projects = base_checks.active_projects(db, change.repo, change.branch)
    if change.kind == base_checks.RED_KIND:
        manager.note(db, base_red_note(change, item.body, projects))
    elif not base_checks.is_red(db, change.repo, change.branch):
        _resume(manager, db, change.repo, projects)


def _resume(
    manager: Manager, db: Session, repo: str, projects: list[ProjectRow]
) -> None:
    """Ask for the merges that waited, drop the failures that did, and say so.

    The waiting execute Steps need nothing: the app no longer defers them. A
    Task that awaits its checks is asked for too, since this sweep may have read
    a failure of them that is dropped here, and nothing else would wake it.
    """
    tasks = _started_tasks(db, projects)
    held = [task for task in tasks if _blocked_for(task, schedule.BASE_RED)]
    awaiting = [task for task in tasks if _blocked_for(task, schedule.AWAITING_CHECKS)]
    for task in [*held, *awaiting]:
        validate = github.latest_step(db, task, "validate")
        github.request_merge(manager, db, task, validate)
    for task in tasks:
        if waited := unhandled_item_ids(db, task.id, CHECK_KINDS):
            github.mark_handled(manager, db, task, waited)
    manager.note(
        db,
        base_green_note(
            repo,
            _pending_executes(db, [p for p in projects if not p.paused]),
            held,
            [p for p in projects if p.paused],
        ),
    )


def _started_tasks(db: Session, projects: list[ProjectRow]) -> list[TaskRow]:
    return list(
        db.scalars(
            select(TaskRow)
            .where(
                TaskRow.project_id.in_([project.id for project in projects]),
                TaskRow.state.in_(github.STARTED_TASK_STATES),
            )
            .order_by(TaskRow.id)
        )
    )


def _blocked_for(task: TaskRow, reason: str) -> bool:
    return task.state == "blocked" and task.blocked_reason == reason


def _pending_executes(db: Session, projects: list[ProjectRow]) -> list[TaskRow]:
    """Return the Projects' Tasks whose execute Step is waiting to start."""
    return list(
        db.scalars(
            select(TaskRow)
            .join(StepRow, StepRow.task_id == TaskRow.id)
            .where(
                TaskRow.project_id.in_([project.id for project in projects]),
                TaskRow.state == "active",
                StepRow.kind == "execute",
                StepRow.state == "pending",
            )
            .order_by(TaskRow.id)
        )
    )
