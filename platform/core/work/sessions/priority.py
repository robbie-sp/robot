"""Which pending Steps start first when Sessions are limited.

One Step runs at a time per Project or Task. Beyond the limit they start by the
rank of the Step's Project, then owner-initiated first, then oldest first,
leaving out the Steps their app defers. There is no per-app share. Nothing here
stops a running Session.
"""

from typing import TYPE_CHECKING, cast

from sqlalchemy import and_, or_, select

from core.history import FactRow
from core.registry import StepDeferrer
from core.work.projects.models import ProjectRow
from core.work.steps.models import StepRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp

OWNER_PRINCIPAL = "owner"


def _serial_key(step: StepRow) -> tuple[str, int]:
    """Return what allows one active Step at a time: its Project, else its Task."""
    if step.project_id is not None:
        return ("project", step.project_id)
    # `StepStartRequested` requires a project_id or a task_id.
    return ("task", cast("int", step.task_id))


def _principal(db: Session, fact_id: int | None) -> str | None:
    if fact_id is None:
        return None
    return db.scalars(select(FactRow.principal).where(FactRow.id == fact_id)).first()


def owner_initiated(db: Session, step: StepRow) -> bool:
    """Return whether the owner created the Task the Step is of.

    A Task's id is the id of its `TaskCreated` Fact, whose `request_id` is the
    Request that created it. Only Managers and Core start Steps and create
    Projects, so a Step is owner-initiated through its Task alone.
    """
    if step.task_id is None:
        return False
    created = db.get(FactRow, step.task_id)
    return created is not None and (
        _principal(db, created.request_id) == OWNER_PRINCIPAL
    )


def _rank(db: Session, step: StepRow) -> int:
    """Return the rank of the Step's Project, or 0 if it is of no ranked Project.

    A Step of a done Project or of a Task with no Project so starts first:
    placed after every ranked Project, it could wait forever.
    """
    if step.project_id is None:
        return 0
    rank = db.get_one(ProjectRow, step.project_id).rank
    return 0 if rank is None else rank


def ordered(db: Session, steps: Iterable[StepRow]) -> list[StepRow]:
    """Return `steps` in start order: by rank, owner-initiated first, then by id."""
    return sorted(
        steps,
        key=lambda step: (_rank(db, step), not owner_initiated(db, step), step.id),
    )


def _deferred(db: Session, apps: Mapping[str, InstalledApp], step: StepRow) -> bool:
    """Whether the Step's app holds it back.

    A Step of an app no longer installed is not held: the runner fails it.
    """
    installed = apps.get(step.app)
    return (
        installed is not None
        and isinstance(installed.runtime, StepDeferrer)
        and installed.runtime.defers(db, step)
    )


def eligible(db: Session, apps: Mapping[str, InstalledApp]) -> list[StepRow]:
    """Return the pending Steps that could start but for the Session limit, in order.

    Only Steps of active Projects not paused (a Project Step also of a done one)
    and active Tasks, none its app defers, at most one per Project (or per Task
    with no Project), and none for a Project or Task already running a Step.
    """
    busy = {
        _serial_key(step)
        for step in db.scalars(select(StepRow).where(StepRow.state == "active"))
    }
    pending = db.scalars(
        select(StepRow)
        .outerjoin(ProjectRow, ProjectRow.id == StepRow.project_id)
        .outerjoin(TaskRow, TaskRow.id == StepRow.task_id)
        .where(
            StepRow.state == "pending",
            or_(
                StepRow.project_id.is_(None),
                ProjectRow.state == "active",
                and_(StepRow.task_id.is_(None), ProjectRow.state == "done"),
            ),
            ProjectRow.paused.is_not(True),  # NULL for a Step of no Project
            or_(StepRow.task_id.is_(None), TaskRow.state == "active"),
        )
    )
    result: list[StepRow] = []
    for step in ordered(db, pending):
        if _serial_key(step) in busy or _deferred(db, apps, step):
            continue
        busy.add(_serial_key(step))
        result.append(step)
    return result


def split(
    db: Session,
    apps: Mapping[str, InstalledApp],
    max_sessions: int,
    *,
    draining: bool,
) -> tuple[list[StepRow], list[StepRow]]:
    """Return the Steps to start now and the Steps queued behind the limit.

    While draining, none start and all eligible Steps are queued.
    """
    waiting = eligible(db, apps)
    if draining:
        return [], waiting
    active = db.scalars(select(StepRow.id).where(StepRow.state == "active")).all()
    capacity = max(max_sessions - len(active), 0)
    return waiting[:capacity], waiting[capacity:]
