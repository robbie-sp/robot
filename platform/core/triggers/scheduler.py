"""The Scheduler fires Triggers: schedules by a tick, events as a subscriber.

It names no Task type, Step kind or Fact type: what to do comes from each
Trigger's spec.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast

from sqlalchemy import CursorResult, select, update

from core.db import transaction
from core.history import FactContext, FactRow, append
from core.registry import AppRow
from core.triggers.facts import TriggerMissed
from core.triggers.fire import SCHEDULER_PRINCIPAL, fire, spec_of
from core.triggers.models import TriggerRow
from core.triggers.spec import EventSpec, ScheduleSpec, next_after

if TYPE_CHECKING:
    from pydantic import JsonValue
    from sqlalchemy.orm import Session

    from core.services import Services


def _by_scheduler(db: Session, fact: FactRow) -> bool:
    """Whether the Scheduler made `fact`, or the Request that led to it."""
    if fact.principal == SCHEDULER_PRINCIPAL:
        return True
    if fact.request_id is None:
        return False
    request = db.get(FactRow, fact.request_id)
    return request is not None and request.principal == SCHEDULER_PRINCIPAL


def _matches(where: dict[str, JsonValue], payload: dict[str, JsonValue]) -> bool:
    return all(
        name in payload and payload[name] == value for name, value in where.items()
    )


def _claim(db: Session, trigger_id: int, due_at: datetime, following: datetime) -> bool:
    """Move a Trigger's slot on if it is still `due_at`; return whether it did."""
    claimed = cast(
        "CursorResult",
        db.execute(
            update(TriggerRow)
            .where(TriggerRow.id == trigger_id, TriggerRow.next_fire_at == due_at)
            .values(next_fire_at=following)
        ),
    )
    return claimed.rowcount == 1


class Scheduler:
    """A subscriber that fires event Triggers, and a loop that fires schedules.

    A Trigger of an app that is not live does not fire. A Fact the Scheduler
    caused (its own, or one that a Request of its led to) fires no event Trigger,
    so Triggers cannot chain into a loop.
    """

    name = "core:scheduler"

    def __init__(self, services: Services) -> None:
        self._services = services

    def handle(self, db: Session, fact: FactRow) -> None:
        """Fire each event Trigger whose Fact type and `where` match `fact`."""
        triggers = db.scalars(
            select(TriggerRow)
            .join(AppRow, AppRow.name == TriggerRow.app)
            .where(
                TriggerRow.kind == "event",
                TriggerRow.fact_type == fact.type,
                AppRow.lifecycle == "live",
            )
            .order_by(TriggerRow.id)
        ).all()
        if not triggers or _by_scheduler(db, fact):
            return
        values = {name: str(value) for name, value in fact.payload.items()}
        for trigger_id in [t.id for t in triggers]:
            trigger = db.get(TriggerRow, trigger_id)
            if trigger is None:
                continue
            spec = spec_of(trigger)
            if isinstance(spec, EventSpec) and _matches(spec.where, fact.payload):
                fire(
                    db,
                    self._services.router,
                    trigger,
                    values=values,
                    source=fact,
                    due_at=None,
                    late=False,
                    next_fire_at=None,
                )

    def tick(self, db: Session, now: datetime) -> int:
        """Fire or skip each schedule Trigger due by `now`; return how many fired.

        A slot more than the grace late follows the Trigger's `missed` rule. The
        slot is claimed by an update conditional on it still being due, so two
        ticks fire it once.
        """
        due = db.scalars(
            select(TriggerRow.id)
            .join(AppRow, AppRow.name == TriggerRow.app)
            .where(
                TriggerRow.kind == "schedule",
                TriggerRow.next_fire_at <= now,
                AppRow.lifecycle == "live",
            )
            .order_by(TriggerRow.next_fire_at, TriggerRow.id)
        ).all()
        return sum(self._tick_one(db, trigger_id, now) for trigger_id in due)

    def _tick_one(self, db: Session, trigger_id: int, now: datetime) -> bool:
        trigger = db.get(TriggerRow, trigger_id)
        if trigger is None or trigger.next_fire_at is None:
            return False
        spec = spec_of(trigger)
        if not isinstance(spec, ScheduleSpec) or trigger.next_fire_at > now:
            return False
        due_at = trigger.next_fire_at
        following = next_after(spec, now, anchor=due_at)
        if not _claim(db, trigger_id, due_at, following):
            return False
        late = now - due_at > timedelta(
            seconds=self._services.config.trigger_grace_seconds
        )
        ctx = FactContext(principal=SCHEDULER_PRINCIPAL, app=trigger.app)
        if late and spec.missed == "skip":
            append(
                db,
                TriggerMissed(
                    trigger_id=trigger_id, due_at=due_at, next_fire_at=following
                ),
                ctx,
            )
            return False
        return fire(
            db,
            self._services.router,
            trigger,
            values={"date": now.astimezone(UTC).date().isoformat()},
            source=None,
            due_at=due_at,
            late=late,
            next_fire_at=following,
        )

    def _tick_in_transaction(self) -> None:
        with transaction(self._services.engine, self._services.bus) as db:
            self.tick(db, datetime.now(UTC))

    async def run(self) -> None:
        """Tick, then sleep, until cancelled; an error ends the loop."""
        while True:
            await asyncio.to_thread(self._tick_in_transaction)
            await asyncio.sleep(self._services.config.trigger_tick_seconds)
