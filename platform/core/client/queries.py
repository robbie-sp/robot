from typing import TYPE_CHECKING, Literal

from sqlalchemy import or_, select

from core.client.schemas import (
    AppOut,
    FactOut,
    ItemOut,
    NoteOut,
    ProjectDetailOut,
    ProjectOut,
    QueuedStepOut,
    RequestOut,
    RunningSessionOut,
    SessionOut,
    StepOut,
    TaskDetailOut,
    TaskOut,
)
from core.history import FactRow
from core.inbox import NoteRow
from core.route import RequestRow
from core.sources import ItemRow
from core.work import (
    ProjectRow,
    SessionRow,
    StepRow,
    TaskRow,
    owner_initiated,
    split,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp


def apps(apps: Mapping[str, InstalledApp], front_door: str) -> list[AppOut]:
    """Return each installed app with the fields of an owner Note raised to it."""
    return [
        AppOut(
            name=name,
            note_fields=installed.runtime.owner_note_fields(apps),
            front_door=name == front_door,
            task_types=list(installed.manifest.task_types),
            tasks_need_project=installed.manifest.tasks_need_project,
        )
        for name, installed in apps.items()
    ]


def running_sessions(db: Session) -> list[RunningSessionOut]:
    """Return the Sessions still running, oldest first."""
    rows = db.scalars(
        select(SessionRow).where(SessionRow.state == "running").order_by(SessionRow.id)
    )
    return [RunningSessionOut.model_validate(row) for row in rows]


def queued_steps(
    db: Session,
    apps: Mapping[str, InstalledApp],
    max_sessions: int,
    *,
    draining: bool,
) -> list[QueuedStepOut]:
    """Return the Steps waiting behind the Session limit, in the order they start."""
    _, queued = split(db, apps, max_sessions, draining=draining)
    return [
        QueuedStepOut(
            step_id=step.id,
            app=step.app,
            kind=step.kind,
            project_id=step.project_id,
            task_id=step.task_id,
            owner_initiated=owner_initiated(db, step),
        )
        for step in queued
    ]


def notes(db: Session, state: Literal["open", "all"]) -> list[NoteOut]:
    """Return Notes, newest first; only the open ones for `state == "open"`."""
    query = select(NoteRow).order_by(NoteRow.id.desc())
    if state == "open":
        query = query.where(NoteRow.state == "open")
    return note_outs(db, list(db.scalars(query)))


def note_out(db: Session, row: NoteRow) -> NoteOut:
    """Return one Note with the titles of the Project and Task it relates to."""
    return note_outs(db, [row])[0]


def note_outs(db: Session, rows: Sequence[NoteRow]) -> list[NoteOut]:
    """Return Notes with their Project and Task titles, resolved in two queries.

    A Note's Project is its `project_id`, else its `target_project_id`, else the
    Project of its Task.
    """
    tasks: dict[int | None, tuple[int | None, str]] = {
        task_id: (project_id, title)
        for task_id, project_id, title in db.execute(
            select(TaskRow.id, TaskRow.project_id, TaskRow.title).where(
                TaskRow.id.in_({r.task_id for r in rows if r.task_id is not None})
            )
        ).all()
    }
    project_ids = [
        r.project_id
        or r.target_project_id
        or (tasks[r.task_id][0] if r.task_id is not None else None)
        for r in rows
    ]
    titles: dict[int | None, str] = dict(
        db.execute(
            select(ProjectRow.id, ProjectRow.title).where(
                ProjectRow.id.in_({p for p in project_ids if p is not None})
            )
        ).all()  # type: ignore[arg-type]
    )
    resolved = {"project_title", "task_title"}
    fields = [f for f in NoteOut.model_fields if f not in resolved]
    return [
        NoteOut.model_validate(
            {
                **{f: getattr(row, f) for f in fields},
                "project_title": titles.get(project_id),
                "task_title": None if row.task_id is None else tasks[row.task_id][1],
            },
            from_attributes=True,
        )
        for row, project_id in zip(rows, project_ids, strict=True)
    ]


def _steps(db: Session, rows: Sequence[StepRow]) -> list[StepOut]:
    sessions = db.scalars(
        select(SessionRow)
        .where(SessionRow.step_id.in_([row.id for row in rows]))
        .order_by(SessionRow.id)
    )
    by_step: dict[int, list[SessionOut]] = {row.id: [] for row in rows}
    for session in sessions:
        by_step[session.step_id].append(SessionOut.model_validate(session))
    return [
        StepOut(
            id=row.id,
            project_id=row.project_id,
            task_id=row.task_id,
            kind=row.kind,
            state=row.state,
            input=row.input,
            result=row.result,
            sessions=by_step[row.id],
        )
        for row in rows
    ]


def _task(db: Session, apps: Mapping[str, InstalledApp], row: TaskRow) -> TaskOut:
    task = TaskOut.model_validate(row)
    task.details = apps[row.app].runtime.describe_task(db, row.id)
    latest = db.scalars(
        select(StepRow).where(StepRow.task_id == row.id).order_by(StepRow.id.desc())
    ).first()
    if latest is not None:
        task.current_step_kind = latest.kind
        task.current_step_state = latest.state
    return task


def tasks(
    db: Session, apps: Mapping[str, InstalledApp], state: str | None
) -> list[TaskOut]:
    """Tasks in id order; only those in `state` when it is given."""
    query = select(TaskRow).order_by(TaskRow.id)
    if state is not None:
        query = query.where(TaskRow.state == state)
    return [_task(db, apps, row) for row in db.scalars(query)]


def _project(
    db: Session, apps: Mapping[str, InstalledApp], row: ProjectRow
) -> ProjectOut:
    project = ProjectOut.model_validate(row)
    project.details = apps[row.app].runtime.describe_project(db, row.id)
    return project


def projects(db: Session, apps: Mapping[str, InstalledApp]) -> list[ProjectOut]:
    """Active Projects by rank, then the finished ones, most recently active first."""
    rows = db.scalars(
        select(ProjectRow).order_by(
            ProjectRow.rank.asc().nulls_last(), ProjectRow.last_activity_at.desc()
        )
    )
    return [_project(db, apps, row) for row in rows]


def project_detail(
    db: Session, apps: Mapping[str, InstalledApp], project_id: int
) -> ProjectDetailOut | None:
    """Return a Project with its Tasks in position order and its plan Steps."""
    project = db.get(ProjectRow, project_id)
    if project is None:
        return None
    task_rows = db.scalars(
        select(TaskRow)
        .where(TaskRow.project_id == project_id)
        .order_by(TaskRow.position)
    )
    plan_steps = db.scalars(
        select(StepRow)
        .where(StepRow.project_id == project_id, StepRow.task_id.is_(None))
        .order_by(StepRow.id)
    ).all()
    return ProjectDetailOut(
        **_project(db, apps, project).model_dump(),
        tasks=[_task(db, apps, row) for row in task_rows],
        plan_steps=_steps(db, plan_steps),
    )


def task_detail(
    db: Session, apps: Mapping[str, InstalledApp], task_id: int
) -> TaskDetailOut | None:
    """Return a Task with its Steps, Requests, items, Notes and Facts."""
    task = db.get(TaskRow, task_id)
    if task is None:
        return None
    step_rows = db.scalars(
        select(StepRow).where(StepRow.task_id == task_id).order_by(StepRow.id)
    ).all()
    # A Task's own id is the id of its TaskCreated Fact, which names no Task.
    fact_rows = db.scalars(
        select(FactRow)
        .where(or_(FactRow.task_id == task_id, FactRow.id == task_id))
        .order_by(FactRow.id)
    ).all()
    request_rows = db.execute(
        select(RequestRow, FactRow)
        .join(FactRow, FactRow.id == RequestRow.id)
        .where(FactRow.task_id == task_id)
        .order_by(RequestRow.id)
    )
    return TaskDetailOut(
        **_task(db, apps, task).model_dump(),
        steps=_steps(db, step_rows),
        requests=[
            RequestOut(
                id=request.id,
                type=request.type,
                principal=request.principal,
                gate=request.gate,
                state=request.state,
                note_id=request.note_id,
                at=fact.at,
                payload=fact.payload,
            )
            for request, fact in request_rows
        ],
        items=[
            ItemOut.model_validate(row)
            for row in db.scalars(
                select(ItemRow).where(ItemRow.task_id == task_id).order_by(ItemRow.id)
            )
        ],
        notes=note_outs(
            db,
            list(
                db.scalars(
                    select(NoteRow)
                    .where(NoteRow.task_id == task_id)
                    .order_by(NoteRow.id)
                )
            ),
        ),
        facts=[FactOut.model_validate(row) for row in fact_rows],
    )
