from pathlib import Path

from sqlalchemy import select

from core.config import Config
from core.history import FactContext, append
from core.policy import AutonomyRow
from core.registry import load_apps
from core.work import (
    CreateOp,
    PlanChange,
    ProjectCreateRequested,
    ProjectPlanChangeRequested,
    ProjectRow,
    StepRow,
    StepStartRequested,
    TaskRow,
)

FIXTURE_APPS = Path(__file__).resolve().parent / "fixture_apps"
MANAGER = FactContext(principal="manager:development", app="development")
OWNER = FactContext(principal="owner", app="development")
WORKER = FactContext(principal="core:work", app="development")


def installed_apps():
    """Development and the echo fixture app, for registering work's handlers."""
    return load_apps(Config()) | load_apps(Config(apps_dir=FIXTURE_APPS))


def create_project(db, router, slug="attended", repo="robbie-sp/robot"):
    router.submit(
        db,
        ProjectCreateRequested(
            repo=repo,
            base_branch="main",
            title="Attended Sessions",
            goal="Attend plan Steps",
            slug=slug,
            owner_note_id=None,
        ),
        MANAGER,
    )
    return db.scalars(select(ProjectRow.id).order_by(ProjectRow.id.desc())).first()


def start_step(db, router, project_id, task_id=None, kind="plan", **step_input):
    router.submit(
        db,
        StepStartRequested(
            kind=kind, project_id=project_id, task_id=task_id, input=step_input
        ),
        MANAGER,
    )
    return db.scalars(select(StepRow.id).order_by(StepRow.id.desc())).first()


def seed_levels(db, app, levels):
    """Insert rows for the gates without one, at any level, past Policy's floor.

    Like `seed`, a gate that already has a row keeps its level.
    """
    for gate, level in levels.items():
        if db.get(AutonomyRow, (app, gate)) is None:
            db.add(AutonomyRow(app=app, gate=gate, level=level, pinned=False))
    db.flush()


def apply_plan(db, router, project_id, change):
    """Apply a plan change at act_silently, under a fresh Project plan Step."""
    seed_levels(db, "development", {"change_project_plan": "act_silently"})
    step_id = start_step(db, router, project_id)
    router.submit(
        db,
        ProjectPlanChangeRequested(
            project_id=project_id,
            step_id=step_id,
            change=change,
            summary="plan",
            breakdown=False,
        ),
        MANAGER.model_copy(update={"project_id": project_id, "step_id": step_id}),
    )
    return step_id


def add_tasks(db, router, project_id, *titles):
    """Create build Tasks in order, each just before the cleanup Task."""
    ops = [
        CreateOp(op="create", title=title, description=f"{title}.", after=None)
        for title in titles
    ]
    apply_plan(db, router, project_id, PlanChange(ops=ops))
    return [
        task_id
        for task_id, _ in ordered(db, project_id)
        if task_id != cleanup_id(db, project_id)
    ]


def cleanup_id(db, project_id):
    return db.scalars(
        select(TaskRow.id).where(
            TaskRow.project_id == project_id, TaskRow.task_type == "cleanup"
        )
    ).one()


def ordered(db, project_id):
    """The Project's (task id, title) pairs in position order."""
    return [
        (task.id, task.title)
        for task in db.scalars(
            select(TaskRow)
            .where(TaskRow.project_id == project_id)
            .order_by(TaskRow.position)
        )
    ]


def positions(db, project_id):
    return list(
        db.scalars(
            select(TaskRow.position)
            .where(TaskRow.project_id == project_id)
            .order_by(TaskRow.position)
        )
    )


def append_fact(db, payload, project_id, task_id=None, step_id=None):
    return append(
        db,
        payload,
        WORKER.model_copy(
            update={"project_id": project_id, "task_id": task_id, "step_id": step_id}
        ),
    )
