"""Working documents: a Project's design and its Tasks' plans, as versions.

A document is identified by its Project, optional Task, `kind` and an integer
`version` counted from 1 within that key. A version is a directory under
`artifacts/` holding `document.md` and its visuals, indexed by `DevDocumentRow`.
"""

import os
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

from sqlalchemy import select

from core.history import FactContext, FactPayload, append
from development.models import DevDocumentRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.work import StepRow, TaskRow

PROJECT_DESIGN: Final = "project_design"
TASK_PLAN: Final = "task_plan"
DOCUMENT_FILE: Final = "document.md"
DOCUMENT_DIR_NAME: Final = "document"
# Where a Step finds the documents it may read, inside its worktree.
WORKING_DOCUMENTS_DIR: Final = ".working-documents"


class DocumentStored(FactPayload):
    """A document version that no Step wrote: imported, or the owner's own.

    `path` is the version's directory relative to `artifacts/`; the version is
    accepted at once. `source` says where it came from (`import`, `owner_note`).
    """

    kind: str
    task_id: int | None
    path: str
    source: str


def step_document_path(run_id: str) -> str:
    """Return the artifacts-relative directory a Session writes its document to."""
    return f"sessions/{run_id}/{DOCUMENT_DIR_NAME}"


def stored_path(project_id: int, kind: str, task_id: int | None, version: int) -> str:
    """Return the artifacts-relative directory of a version with no Step."""
    key = kind if task_id is None else f"{kind}-task-{task_id}"
    return f"documents/{project_id}/{key}/v{version}"


def next_version(db: Session, project_id: int, task_id: int | None, kind: str) -> int:
    """Return the number the next version of this key takes."""
    latest = db.scalars(
        select(DevDocumentRow.version)
        .where(*_key(project_id, task_id, kind))
        .order_by(DevDocumentRow.version.desc())
    ).first()
    return 1 if latest is None else latest + 1


def _key(project_id: int, task_id: int | None, kind: str) -> list:
    return [
        DevDocumentRow.project_id == project_id,
        DevDocumentRow.task_id.is_(None)
        if task_id is None
        else DevDocumentRow.task_id == task_id,
        DevDocumentRow.kind == kind,
    ]


def supersede(
    db: Session,
    project_id: int,
    task_id: int | None,
    kind: str,
    state: str,
) -> None:
    """Mark every version of this key that is in `state` superseded."""
    for row in db.scalars(
        select(DevDocumentRow).where(
            *_key(project_id, task_id, kind), DevDocumentRow.state == state
        )
    ):
        row.state = "superseded"


def versions(db: Session, project_id: int) -> list[DevDocumentRow]:
    """Return every version of the Project's documents, oldest first."""
    return list(
        db.scalars(
            select(DevDocumentRow)
            .where(DevDocumentRow.project_id == project_id)
            .order_by(DevDocumentRow.id)
        )
    )


def latest(
    db: Session, project_id: int, task_id: int | None, kind: str, state: str
) -> DevDocumentRow | None:
    """Return the newest version of this key in `state`, if there is one."""
    return db.scalars(
        select(DevDocumentRow)
        .where(*_key(project_id, task_id, kind), DevDocumentRow.state == state)
        .order_by(DevDocumentRow.version.desc())
    ).first()


def read(artifacts: Path, row: DevDocumentRow) -> str | None:
    """Return the version's markdown, or None if its file is gone."""
    path = artifacts / row.path / DOCUMENT_FILE
    return path.read_text() if path.is_file() else None


@dataclass(frozen=True)
class WorkingDocument:
    """A version a Step may read, and where it is copied to in the worktree."""

    label: str
    row: DevDocumentRow
    name: str

    @property
    def relative(self) -> str:
        """Return the document file's path relative to the worktree."""
        return f"{WORKING_DOCUMENTS_DIR}/{self.name}/{DOCUMENT_FILE}"


def _writable(path: Path) -> None:
    """Make `path` and everything under it writable, so it can be removed."""
    for root, dirs, files in os.walk(path):
        for name in [*dirs, *files]:
            (Path(root) / name).chmod(stat.S_IRWXU)
    path.chmod(stat.S_IRWXU)


def place(
    workdir: Path, artifacts: Path | None, documents: list[WorkingDocument]
) -> None:
    """Copy `documents` read-only into the worktree, replacing what was there."""
    target = workdir / WORKING_DOCUMENTS_DIR
    if target.exists():
        _writable(target)
        shutil.rmtree(target)
    if not documents:
        return
    if artifacts is None:
        msg = "no artifacts directory to copy working documents from"
        raise RuntimeError(msg)
    for document in documents:
        shutil.copytree(artifacts / document.row.path, target / document.name)
    for root, dirs, files in os.walk(target):
        for name in files:
            (Path(root) / name).chmod(stat.S_IRUSR)
        for name in dirs:
            (Path(root) / name).chmod(stat.S_IRUSR | stat.S_IXUSR)
    target.chmod(stat.S_IRUSR | stat.S_IXUSR)


@dataclass(frozen=True)
class Selection:
    """What a Step is handed: the versions to copy, and what has no version.

    `unwritten` lines point the Step at a Task's section in the Project design,
    for a Task planned before documents were versions.
    """

    documents: list[WorkingDocument]
    unwritten: list[str]


def section_heading(task: TaskRow) -> str:
    """Return the heading of a Task's section in a Project design."""
    return f"## Task {task.position}: {task.title}"


def _position(task: TaskRow) -> int:
    """Return a Project Task's position; every Task of a Project has one."""
    return cast("int", task.position)


def _section_pointer(task: TaskRow) -> str:
    return (
        f"- Task {task.position} ({task.title}) has no plan document: read its "
        f"section, headed `{section_heading(task)}`, in the Project design"
    )


def _earlier_plans(
    db: Session, project_id: int, tasks: list[TaskRow], task: TaskRow | None
) -> Selection:
    """Choose the accepted plan of each Task before `task` (every Task if None)."""
    chosen: list[WorkingDocument] = []
    unwritten: list[str] = []
    design = latest(db, project_id, None, PROJECT_DESIGN, "accepted")
    for other in tasks:
        if task is not None and _position(other) >= _position(task):
            continue
        plan = latest(db, project_id, other.id, TASK_PLAN, "accepted")
        if plan is not None:
            label = (
                f"Task {other.position} plan: {other.title} (accepted, v{plan.version})"
            )
            chosen.append(WorkingDocument(label, plan, f"task-{other.position}-plan"))
        elif other.state == "done" and design is not None:
            unwritten.append(_section_pointer(other))
    return Selection(chosen, unwritten)


def _own_plan(
    db: Session, step: StepRow, project_id: int, task: TaskRow, *, has_design: bool
) -> Selection:
    """Choose the Task's own plan: the staged one for its plan Step, else accepted."""
    name = f"task-{task.position}-plan"
    if step.kind == "plan":
        staged = latest(db, project_id, task.id, TASK_PLAN, "staged")
        if staged is None:
            return Selection([], [])
        label = f"This Task's plan under review (staged, v{staged.version})"
        return Selection([WorkingDocument(label, staged, name)], [])
    own = latest(db, project_id, task.id, TASK_PLAN, "accepted")
    if own is not None:
        label = f"This Task's plan (accepted, v{own.version})"
        return Selection([WorkingDocument(label, own, name)], [])
    if task.task_type == "build" and has_design:
        return Selection([], [_section_pointer(task)])
    return Selection([], [])


def select_for_step(
    db: Session, step: StepRow, tasks: list[TaskRow], task: TaskRow | None
) -> Selection:
    """Choose the working documents `step` may read.

    Every Step gets the accepted Project design and the accepted plan of each
    earlier Task. A Task's plan Step also gets its latest staged plan, to
    revise on feedback; its other Steps get its own accepted plan.
    """
    project_id = cast("int", step.project_id)
    design = latest(db, project_id, None, PROJECT_DESIGN, "accepted")
    parts = [_earlier_plans(db, project_id, tasks, task)]
    if task is not None:
        parts.append(
            _own_plan(db, step, project_id, task, has_design=design is not None)
        )
    chosen = (
        []
        if design is None
        else [
            WorkingDocument(
                f"Project design (accepted, v{design.version})", design, PROJECT_DESIGN
            )
        ]
    )
    for part in parts:
        chosen.extend(part.documents)
    return Selection(chosen, [line for part in parts for line in part.unwritten])


def store(  # noqa: PLR0913
    db: Session,
    artifacts: Path,
    *,
    principal: str,
    project_id: int,
    kind: str,
    text: str,
    source: str,
    task_id: int | None = None,
) -> None:
    """Store `text` as the next version of a document with no Step, accepted.

    It writes the version's directory, then appends `DocumentStored`.
    """
    path = stored_path(
        project_id, kind, task_id, next_version(db, project_id, task_id, kind)
    )
    directory = artifacts / path
    directory.mkdir(parents=True)
    (directory / DOCUMENT_FILE).write_text(text)
    append(
        db,
        DocumentStored(kind=kind, task_id=task_id, path=path, source=source),
        FactContext(principal=principal, app="development", project_id=project_id),
    )


def exclude_working_documents(workdir: Path) -> None:
    """Add the working documents directory to the worktree's git excludes.

    A Session then never sees it as a change to commit.
    """
    exclude = Path(
        subprocess.run(
            [
                "git",
                "-C",
                str(workdir),
                "rev-parse",
                "--path-format=absolute",
                "--git-path",
                "info/exclude",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    line = f"/{WORKING_DOCUMENTS_DIR}/"
    existing = exclude.read_text() if exclude.exists() else ""
    if line in existing.splitlines():
        return
    exclude.parent.mkdir(parents=True, exist_ok=True)
    separator = "" if not existing or existing.endswith("\n") else "\n"
    exclude.write_text(f"{existing}{separator}{line}\n")
