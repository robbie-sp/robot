from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base


class StepRow(Base):
    """A Step: of a Task, or of a Project when `task_id` is None; `app` is theirs."""

    __tablename__ = "steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    project_id: Mapped[int | None]
    task_id: Mapped[int | None]
    kind: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    input: Mapped[dict[str, Any]] = mapped_column(JSON)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
