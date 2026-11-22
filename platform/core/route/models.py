from sqlalchemy import String
from sqlalchemy.orm import (
    Mapped,
    Session,
    mapped_column,
)

from core.db import Base
from core.history import FactRow, register_projector
from core.route.facts import (
    RequestAllowed,
    RequestApproved,
    RequestDeclined,
    RequestDone,
    RequestHeld,
    RequestWithdrawn,
)


class RequestRow(Base):
    """A Request's progress: allowed, held, approved, declined, withdrawn or done."""

    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String)
    principal: Mapped[str] = mapped_column(String)
    app: Mapped[str | None] = mapped_column(String)
    gate: Mapped[str | None] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    note_id: Mapped[int | None]


def _insert(db: Session, request_id: int, gate: str | None, state: str) -> None:
    fact = db.get_one(FactRow, request_id)
    db.add(
        RequestRow(
            id=fact.id,
            type=fact.type,
            principal=fact.principal,
            app=fact.app,
            gate=gate,
            state=state,
            note_id=None,
        )
    )


def _set_state(db: Session, request_id: int, state: str) -> None:
    db.get_one(RequestRow, request_id).state = state


def set_note(db: Session, request_id: int, note_id: int) -> None:
    """Record which Note holds the Request.

    Callable only from a projector (inbox's NoteRaised projector), never from
    a handler or the Router: State tables are written only by projectors.
    """
    db.get_one(RequestRow, request_id).note_id = note_id


def _project_allowed(db: Session, _row: FactRow, payload: RequestAllowed) -> None:
    _insert(db, payload.request_id, payload.gate, "allowed")


def _project_held(db: Session, _row: FactRow, payload: RequestHeld) -> None:
    _insert(db, payload.request_id, payload.gate, "held")


def _project_approved(db: Session, _row: FactRow, payload: RequestApproved) -> None:
    _set_state(db, payload.request_id, "approved")


def _project_declined(db: Session, _row: FactRow, payload: RequestDeclined) -> None:
    _set_state(db, payload.request_id, "declined")


def _project_done(db: Session, _row: FactRow, payload: RequestDone) -> None:
    _set_state(db, payload.request_id, "done")


def _project_withdrawn(db: Session, _row: FactRow, payload: RequestWithdrawn) -> None:
    _set_state(db, payload.request_id, "withdrawn")


register_projector(RequestAllowed, _project_allowed)
register_projector(RequestHeld, _project_held)
register_projector(RequestApproved, _project_approved)
register_projector(RequestDeclined, _project_declined)
register_projector(RequestWithdrawn, _project_withdrawn)
register_projector(RequestDone, _project_done)
