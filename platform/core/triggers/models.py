from datetime import datetime  # noqa: TC003  (SQLAlchemy evaluates field types)
from typing import Any

from sqlalchemy import JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.db import Base
from core.history import FactRow, register_projector
from core.history.models import UtcDateTime
from core.triggers.facts import (
    TriggerCreated,
    TriggerFailed,
    TriggerFired,
    TriggerMissed,
    TriggerRemoved,
    TriggerUpdated,
)
from core.triggers.spec import EventSpec, TriggerSpec


class TriggerRow(Base):
    """A Trigger: its spec and its schedule state, written only by its Facts.

    `id` is the id of the creating Request's Fact. `fact_type` is set for an event
    Trigger, `next_fire_at` for a schedule Trigger.
    """

    __tablename__ = "triggers"
    __table_args__ = (UniqueConstraint("app", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    fact_type: Mapped[str | None] = mapped_column(String, index=True)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)
    origin: Mapped[str] = mapped_column(String)
    next_fire_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_fired_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


def _fact_type(spec: TriggerSpec) -> str | None:
    return spec.fact if isinstance(spec, EventSpec) else None


def _created(db: Session, _row: FactRow, payload: TriggerCreated) -> None:
    db.add(
        TriggerRow(
            id=payload.trigger_id,
            app=payload.app,
            name=payload.spec.name,
            kind=payload.spec.kind,
            fact_type=_fact_type(payload.spec),
            spec=payload.spec.model_dump(mode="json"),
            origin=payload.origin,
            next_fire_at=payload.next_fire_at,
            last_fired_at=None,
        )
    )


def _updated(db: Session, _row: FactRow, payload: TriggerUpdated) -> None:
    trigger = db.get_one(TriggerRow, payload.trigger_id)
    trigger.kind = payload.spec.kind
    trigger.fact_type = _fact_type(payload.spec)
    trigger.spec = payload.spec.model_dump(mode="json")
    trigger.next_fire_at = payload.next_fire_at


def _removed(db: Session, _row: FactRow, payload: TriggerRemoved) -> None:
    db.delete(db.get_one(TriggerRow, payload.trigger_id))


def _fired(db: Session, row: FactRow, payload: TriggerFired) -> None:
    trigger = db.get_one(TriggerRow, payload.trigger_id)
    trigger.last_fired_at = row.at
    trigger.next_fire_at = payload.next_fire_at


def _moved_on(
    db: Session, _row: FactRow, payload: TriggerMissed | TriggerFailed
) -> None:
    db.get_one(TriggerRow, payload.trigger_id).next_fire_at = payload.next_fire_at


register_projector(TriggerCreated, _created)
register_projector(TriggerUpdated, _updated)
register_projector(TriggerRemoved, _removed)
register_projector(TriggerFired, _fired)
register_projector(TriggerMissed, _moved_on)
register_projector(TriggerFailed, _moved_on)
