"""Development's own tables, projected from the log by `development.projectors`."""

from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base

type PrState = Literal["open", "merged", "closed"]


class DevProjectSubject(BaseModel):
    """A Development Project's `subject`: projected into its `DevProjectRow`."""

    model_config = ConfigDict(extra="forbid")

    repo: str
    base_branch: str
    slug: str


class DevProjectRow(Base):
    """A Development Project: the repo it changes and its working slug."""

    __tablename__ = "dev_projects"

    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    repo: Mapped[str] = mapped_column(String)
    base_branch: Mapped[str] = mapped_column(String)
    slug: Mapped[str] = mapped_column(String, unique=True)


class DevTaskRow(Base):
    """A Development Task: its branch, its pull request and its validate rounds."""

    __tablename__ = "dev_tasks"

    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), primary_key=True)
    branch: Mapped[str | None] = mapped_column(String)
    pr_number: Mapped[int | None]
    pr_url: Mapped[str | None] = mapped_column(String)
    pr_state: Mapped[PrState | None] = mapped_column(String)
    plan_commit: Mapped[str | None] = mapped_column(String)
    validate_failures: Mapped[int]
