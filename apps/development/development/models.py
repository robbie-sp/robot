"""Development's own tables, projected from the log by `development.projectors`."""

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base

if TYPE_CHECKING:
    from core.work import StepRow, TaskRow

type PrState = Literal["open", "merged", "closed"]


class OwnerNoteSubject(BaseModel):
    """An owner Note's `subject`: the repo its new Project changes."""

    model_config = ConfigDict(extra="forbid")

    repo: str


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


def project_id_of(row: TaskRow | StepRow) -> int:
    """Return the Project a Development Task or Step belongs to; each has one."""
    if row.project_id is None:
        msg = f"{type(row).__name__} {row.id} belongs to no Project"
        raise ValueError(msg)
    return row.project_id
