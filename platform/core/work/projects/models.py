from datetime import datetime  # noqa: TC003

from sqlalchemy import String
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.db import Base
from core.history.models import UtcDateTime


class ProjectRow(Base):
    """A Project: active until completed or abandoned.

    `rank` is its place among the active Projects, 1 being the highest; it is
    None unless the Project is active. While `paused`, which only an active
    Project can be, none of its Steps or Tasks starts.
    """

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    goal: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    rank: Mapped[int | None]
    paused: Mapped[bool]
    last_activity_at: Mapped[datetime] = mapped_column(UtcDateTime)
    consecutive_failures: Mapped[int]


def active_project_app(db: Session, project_id: int) -> str | None:
    """Return the app of the active Project with this id; None if there is none."""
    project = db.get(ProjectRow, project_id)
    return project.app if project is not None and project.state == "active" else None


def noteable_project_app(db: Session, project_id: int) -> str | None:
    """Return the app of the active or done Project with this id; else None."""
    project = db.get(ProjectRow, project_id)
    if project is None or project.state not in ("active", "done"):
        return None
    return project.app


def touch_activity(db: Session, project_id: int | None, at: datetime) -> None:
    """Record activity on a Project, if there is one; callable only from a projector."""
    if project_id is None:
        return
    db.get_one(ProjectRow, project_id).last_activity_at = at
