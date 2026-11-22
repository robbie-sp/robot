from datetime import datetime  # noqa: TC003

from sqlalchemy import String
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.db import Base
from core.history.models import UtcDateTime


class ProjectRow(Base):
    """A Project: active until completed or abandoned."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    slug: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    goal: Mapped[str] = mapped_column(String)
    repo: Mapped[str] = mapped_column(String)
    base_branch: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    last_activity_at: Mapped[datetime] = mapped_column(UtcDateTime)
    consecutive_failures: Mapped[int]


def project_is_active(db: Session, project_id: int) -> bool:
    """Whether a Project with this id exists and is active."""
    project = db.get(ProjectRow, project_id)
    return project is not None and project.state == "active"


def touch_activity(db: Session, project_id: int, at: datetime) -> None:
    """Record activity on a Project; callable only from a projector."""
    db.get_one(ProjectRow, project_id).last_activity_at = at
