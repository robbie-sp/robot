from typing import TYPE_CHECKING

from core.history import FactRow, register_projector
from core.work.projects.facts import (
    ProjectAbandoned,
    ProjectCompleted,
    ProjectCreated,
    ProjectPlanChanged,
    ProjectRevised,
)
from core.work.projects.models import ProjectRow, touch_activity

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _project_created(db: Session, row: FactRow, payload: ProjectCreated) -> None:
    if row.app is None:
        msg = "a Project needs an app"
        raise ValueError(msg)
    db.add(
        ProjectRow(
            id=payload.project_id,
            app=row.app,
            slug=payload.slug,
            title=payload.title,
            goal=payload.goal,
            repo=payload.repo,
            base_branch=payload.base_branch,
            state="active",
            last_activity_at=row.at,
            consecutive_failures=0,
        )
    )


def _project_revised(db: Session, row: FactRow, payload: ProjectRevised) -> None:
    project = db.get_one(ProjectRow, payload.project_id)
    project.title = payload.title
    project.goal = payload.goal
    touch_activity(db, payload.project_id, row.at)


def _project_plan_changed(
    db: Session, row: FactRow, payload: ProjectPlanChanged
) -> None:
    touch_activity(db, payload.project_id, row.at)


def _project_abandoned(db: Session, row: FactRow, payload: ProjectAbandoned) -> None:
    db.get_one(ProjectRow, payload.project_id).state = "abandoned"
    touch_activity(db, payload.project_id, row.at)


def _project_completed(db: Session, row: FactRow, payload: ProjectCompleted) -> None:
    db.get_one(ProjectRow, payload.project_id).state = "done"
    touch_activity(db, payload.project_id, row.at)


register_projector(ProjectCreated, _project_created)
register_projector(ProjectRevised, _project_revised)
register_projector(ProjectPlanChanged, _project_plan_changed)
register_projector(ProjectAbandoned, _project_abandoned)
register_projector(ProjectCompleted, _project_completed)
