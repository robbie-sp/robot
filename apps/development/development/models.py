"""Development's own tables, projected from the log by `development.projectors`."""

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base
from core.history import FactPayload

if TYPE_CHECKING:
    from core.work import StepRow, TaskRow

type PrState = Literal["open", "merged", "closed"]


class OwnerNoteSubject(BaseModel):
    """An owner Note's `subject`: the repo its new Project changes."""

    model_config = ConfigDict(extra="forbid")

    repo: str
    # A new Project's design is the Note's text: stored as its design v1.
    document: Literal["project_design"] | None = None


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


class TaskStacked(FactPayload):
    """A Task's base changed: built on another Task's branch, or on the base branch.

    `base_task_id` is the Task beneath, None once the Task is based on the Project's
    base branch. How far its branch has got with that base is read from git.
    """

    task_id: int
    base_task_id: int | None


class DevTaskRow(Base):
    """A Development Task: its branch, its pull request and its validate rounds."""

    __tablename__ = "dev_tasks"

    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), primary_key=True)
    branch: Mapped[str | None] = mapped_column(String)
    pr_number: Mapped[int | None]
    pr_url: Mapped[str | None] = mapped_column(String)
    pr_state: Mapped[PrState | None] = mapped_column(String)
    validate_failures: Mapped[int]
    base_task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"))


class DevRepositoryRow(Base):
    """Whether a repository's base branch is red; one with no row is green.

    `item_id` is the item of the change that recorded this.
    """

    __tablename__ = "dev_repositories"

    repo: Mapped[str] = mapped_column(String, primary_key=True)
    branch: Mapped[str] = mapped_column(String, primary_key=True)
    red: Mapped[bool]
    item_id: Mapped[int]


type DocumentState = Literal["staged", "accepted", "superseded"]


class DevDocumentRow(Base):
    """One version of a working document: a Project's design or a Task's plan.

    `body` is the markdown itself, kept in this table with the version's state;
    it is never rewritten, so an accepted version stays fixed.
    `step_id` is the plan Step that wrote it, None for an imported or owner
    document.
    """

    __tablename__ = "dev_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"))
    kind: Mapped[str] = mapped_column(String)
    version: Mapped[int]
    state: Mapped[DocumentState] = mapped_column(String)
    step_id: Mapped[int | None] = mapped_column(ForeignKey("steps.id"))
    body: Mapped[str] = mapped_column(Text)


def project_id_of(row: TaskRow | StepRow) -> int:
    """Return the Project a Development Task or Step belongs to; each has one."""
    if row.project_id is None:
        msg = f"{type(row).__name__} {row.id} belongs to no Project"
        raise ValueError(msg)
    return row.project_id


CLOSED_TASK_STATES = ("done", "abandoned")


def base_gone(beneath: TaskRow, dev: DevTaskRow) -> bool:
    """Whether a Task beneath merged or closed, so its branch is no longer a base."""
    return beneath.state in CLOSED_TASK_STATES or dev.pr_state in {"merged", "closed"}
