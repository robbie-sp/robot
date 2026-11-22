from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base


class TaskRow(Base):
    """A Task, ordered by `position` within its Project; dense, cleanup last."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int]
    app: Mapped[str] = mapped_column(String)
    task_type: Mapped[str] = mapped_column(String)
    position: Mapped[int]
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    blocked_on: Mapped[str | None] = mapped_column(String)
    blocked_reason: Mapped[str | None] = mapped_column(String)
    consecutive_failures: Mapped[int]
    validate_failures: Mapped[int]
    branch: Mapped[str | None] = mapped_column(String)
    pr_number: Mapped[int | None]
    pr_url: Mapped[str | None] = mapped_column(String)
