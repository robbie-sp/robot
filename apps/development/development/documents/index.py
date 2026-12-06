"""The document index: versions in Development's State, and storing one.

A document is identified by its Project, optional Task, `kind` and an integer
`version` counted from 1 within that key. A version is a `DevDocumentRow`: its
markdown, its state and the Step that wrote it.
"""

from typing import TYPE_CHECKING, Final, Literal

from sqlalchemy import select

from core.history import FactContext, FactPayload, append
from development.models import DevDocumentRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

PROJECT_DESIGN: Final = "project_design"
TASK_PLAN: Final = "task_plan"
DOCUMENT_FILE: Final = "document.md"
DOCUMENT_DIR_NAME: Final = "document"


class DocumentStored(FactPayload):
    """A document version that no Step wrote: imported, or the owner's own.

    `text` is the markdown. `state` is `accepted` for a document imported
    with a Project that predates its gate, and `staged` for a captured design,
    which its Project's design Step checks and completes before the owner
    accepts it; Facts written before `state` existed replay as accepted.
    `source` says where it came from (`import`, `owner_note`).
    """

    kind: str
    task_id: int | None
    text: str
    source: str
    state: Literal["staged", "accepted"] = "accepted"


def step_document_path(run_id: str) -> str:
    """Return the artifacts-relative directory a Session writes its document to."""
    return f"sessions/{run_id}/{DOCUMENT_DIR_NAME}"


def next_version(db: Session, project_id: int, task_id: int | None, kind: str) -> int:
    """Return the number the next version of this key takes."""
    latest = db.scalars(
        select(DevDocumentRow.version)
        .where(*key(project_id, task_id, kind))
        .order_by(DevDocumentRow.version.desc())
    ).first()
    return 1 if latest is None else latest + 1


def key(project_id: int, task_id: int | None, kind: str) -> list:
    """Return the filters that select the versions of one document."""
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
            *key(project_id, task_id, kind), DevDocumentRow.state == state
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
        .where(*key(project_id, task_id, kind), DevDocumentRow.state == state)
        .order_by(DevDocumentRow.version.desc())
    ).first()


def store(  # noqa: PLR0913
    db: Session,
    *,
    principal: str,
    project_id: int,
    kind: str,
    text: str,
    source: str,
    task_id: int | None = None,
    state: Literal["staged", "accepted"] = "accepted",
) -> None:
    """Store `text` as the next version of a document with no Step, in `state`.

    It appends `DocumentStored`, which the projector turns into the version.
    """
    append(
        db,
        DocumentStored(
            kind=kind, task_id=task_id, text=text, source=source, state=state
        ),
        FactContext(principal=principal, app="development", project_id=project_id),
    )
