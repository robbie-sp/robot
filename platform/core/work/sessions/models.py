from datetime import datetime  # noqa: TC003
from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.db import Base
from core.history import FactRow, register_projector
from core.history.models import UtcDateTime
from core.work.projects.models import touch_activity
from core.work.sessions.facts import (
    SessionEnded,
    SessionFailed,
    SessionInterrupted,
    SessionStarted,
)
from core.work.steps.models import StepRow


class SessionRow(Base):
    """A Session working one Step; its id is the id of its SessionStarted Fact."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    step_id: Mapped[int]
    run_id: Mapped[str] = mapped_column(String)
    mode: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String)
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    outcome: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String)
    tokens: Mapped[int | None]
    cost_usd: Mapped[float | None]
    model_calls: Mapped[int] = mapped_column(default=0, server_default="0")
    model_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    model_cost_usd: Mapped[float] = mapped_column(default=0.0, server_default="0")


def _session_started(db: Session, row: FactRow, payload: SessionStarted) -> None:
    db.add(
        SessionRow(
            id=row.id,
            step_id=payload.step_id,
            run_id=payload.run_id,
            mode="unattended",
            state="running",
            started_at=row.at,
            ended_at=None,
            outcome=None,
            error=None,
            tokens=None,
            cost_usd=None,
        )
    )
    touch_activity(db, db.get_one(StepRow, payload.step_id).project_id, row.at)


def _finish(db: Session, row: FactRow, session_id: int, state: str) -> SessionRow:
    session = db.get_one(SessionRow, session_id)
    session.state = state
    session.ended_at = row.at
    touch_activity(db, db.get_one(StepRow, session.step_id).project_id, row.at)
    return session


def _session_ended(db: Session, row: FactRow, payload: SessionEnded) -> None:
    session = _finish(db, row, payload.session_id, "ended")
    session.outcome = payload.outcome
    session.tokens = payload.tokens
    session.cost_usd = payload.cost_usd


def _session_failed(db: Session, row: FactRow, payload: SessionFailed) -> None:
    session = _finish(db, row, payload.session_id, "failed")
    session.error = payload.error
    session.tokens = payload.tokens
    session.cost_usd = payload.cost_usd


def _session_interrupted(
    db: Session, row: FactRow, payload: SessionInterrupted
) -> None:
    _finish(db, row, payload.session_id, "interrupted")


register_projector(SessionStarted, _session_started)
register_projector(SessionEnded, _session_ended)
register_projector(SessionFailed, _session_failed)
register_projector(SessionInterrupted, _session_interrupted)
