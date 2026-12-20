from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.db import Base
from core.history import FactRow, register_projector
from core.inbox.notes import NoteAnswered, NoteCleared, NoteForwarded, NoteRaised
from core.route import set_note


class NoteRow(Base):
    """A Note: open until answered by the owner or cleared by the Manager."""

    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    kind: Mapped[str | None] = mapped_column(String)
    priority: Mapped[str] = mapped_column(String)
    raised_by: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    body_md: Mapped[str] = mapped_column(String)
    provenance: Mapped[dict[str, str]] = mapped_column(JSON)
    responses: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    project_id: Mapped[int | None]
    task_id: Mapped[int | None]
    request_id: Mapped[int | None]
    state: Mapped[str] = mapped_column(String)
    answer: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    target_project_id: Mapped[int | None]
    link: Mapped[str | None] = mapped_column(String)
    why: Mapped[str | None] = mapped_column(String)
    exact_action: Mapped[str | None] = mapped_column(String)
    envelope: Mapped[dict[str, Any] | None] = mapped_column(JSON)


def _project_raised(db: Session, _row: FactRow, payload: NoteRaised) -> None:
    db.add(
        NoteRow(
            id=payload.note_id,
            app=payload.app,
            kind=payload.kind,
            priority=payload.priority,
            raised_by=payload.raised_by,
            title=payload.title,
            body_md=payload.body_md,
            provenance=payload.provenance,
            responses=[r.model_dump() for r in payload.responses],
            project_id=payload.project_id,
            task_id=payload.task_id,
            request_id=payload.request_id,
            state="open",
            answer=None,
            target_project_id=payload.target_project_id,
            link=None,
            why=payload.why,
            exact_action=payload.exact_action,
            envelope=None
            if payload.envelope is None
            else payload.envelope.model_dump(mode="json"),
        )
    )
    if payload.request_id is not None:
        set_note(db, payload.request_id, payload.note_id)


def _project_answered(db: Session, _row: FactRow, payload: NoteAnswered) -> None:
    note = db.get_one(NoteRow, payload.note_id)
    note.state = "answered"
    note.answer = {"response": payload.response, "text": payload.text}


def _project_cleared(db: Session, _row: FactRow, payload: NoteCleared) -> None:
    note = db.get_one(NoteRow, payload.note_id)
    note.state = "cleared"
    note.link = payload.link


def _project_forwarded(db: Session, _row: FactRow, payload: NoteForwarded) -> None:
    db.get_one(NoteRow, payload.note_id).app = payload.to_app


register_projector(NoteRaised, _project_raised)
register_projector(NoteForwarded, _project_forwarded)
register_projector(NoteAnswered, _project_answered)
register_projector(NoteCleared, _project_cleared)
