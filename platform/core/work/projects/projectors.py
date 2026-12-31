from typing import TYPE_CHECKING

from core.history import FactRow, register_projector
from core.work.projects.facts import (
    ProjectAbandoned,
    ProjectCompleted,
    ProjectCreated,
    ProjectPaused,
    ProjectPlanChanged,
    ProjectRanked,
    ProjectReopened,
    ProjectRevised,
    ProjectUnpaused,
)
from core.work.projects.models import ProjectRow, touch_activity
from core.work.projects.ranking import move, rank_last, unrank

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _project_created(db: Session, row: FactRow, payload: ProjectCreated) -> None:
    if row.app is None:
        msg = "a Project needs an app"
        raise ValueError(msg)
    project = ProjectRow(
        id=payload.project_id,
        app=row.app,
        title=payload.title,
        goal=payload.goal,
        state="active",
        paused=False,
        last_activity_at=row.at,
        consecutive_failures=0,
    )
    rank_last(db, project)
    db.add(project)


def _project_revised(db: Session, row: FactRow, payload: ProjectRevised) -> None:
    project = db.get_one(ProjectRow, payload.project_id)
    project.title = payload.title
    project.goal = payload.goal
    touch_activity(db, payload.project_id, row.at)


def _project_ranked(db: Session, _row: FactRow, payload: ProjectRanked) -> None:
    move(db, db.get_one(ProjectRow, payload.project_id), payload.rank)


def _project_paused(db: Session, _row: FactRow, payload: ProjectPaused) -> None:
    db.get_one(ProjectRow, payload.project_id).paused = True


def _project_unpaused(db: Session, _row: FactRow, payload: ProjectUnpaused) -> None:
    db.get_one(ProjectRow, payload.project_id).paused = False


def _project_plan_changed(
    db: Session, row: FactRow, payload: ProjectPlanChanged
) -> None:
    touch_activity(db, payload.project_id, row.at)


def _project_abandoned(db: Session, row: FactRow, payload: ProjectAbandoned) -> None:
    project = db.get_one(ProjectRow, payload.project_id)
    project.state = "abandoned"
    project.paused = False
    unrank(db, project)
    touch_activity(db, payload.project_id, row.at)


def _project_completed(db: Session, row: FactRow, payload: ProjectCompleted) -> None:
    project = db.get_one(ProjectRow, payload.project_id)
    project.state = "done"
    project.paused = False
    unrank(db, project)
    touch_activity(db, payload.project_id, row.at)


register_projector(ProjectCreated, _project_created)


def _project_reopened(db: Session, row: FactRow, payload: ProjectReopened) -> None:
    project = db.get_one(ProjectRow, payload.project_id)
    project.state = "active"
    rank_last(db, project)
    touch_activity(db, payload.project_id, row.at)


register_projector(ProjectReopened, _project_reopened)
register_projector(ProjectRevised, _project_revised)
register_projector(ProjectRanked, _project_ranked)
register_projector(ProjectPaused, _project_paused)
register_projector(ProjectUnpaused, _project_unpaused)
register_projector(ProjectPlanChanged, _project_plan_changed)
register_projector(ProjectAbandoned, _project_abandoned)
register_projector(ProjectCompleted, _project_completed)
