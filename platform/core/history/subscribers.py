import asyncio
import logging
from typing import TYPE_CHECKING, Protocol

from core.db import transaction
from core.history.log import facts_after
from core.history.models import CursorRow, FactRow

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from core.history.bus import Bus

logger = logging.getLogger(__name__)


class Subscriber(Protocol):
    """Something that reacts to each Fact, in order, exactly once."""

    name: str

    def handle(self, db: Session, fact: FactRow) -> None:
        """React to `fact`; writes join the transaction that advances the cursor."""
        ...


class SubscriberRunner:
    """Feeds the log to each subscriber from its cursor, one transaction per Fact."""

    def __init__(
        self, engine: Engine, bus: Bus, subscribers: Sequence[Subscriber]
    ) -> None:
        self._engine = engine
        self._bus = bus
        self.subscribers = subscribers
        self.stopped: dict[str, str] = {}
        self.failed = asyncio.Event()

    def catch_up(self, sub: Subscriber) -> int:
        """Handle every Fact after `sub`'s cursor; return how many were handled."""
        handled = 0
        while self._handle_next(sub):
            handled += 1
            self._bus.wake()
        return handled

    def catch_up_all(self) -> None:
        """Bring every subscriber up to date once; a failure propagates."""
        for sub in self.subscribers:
            self.catch_up(sub)

    def _handle_next(self, sub: Subscriber) -> bool:
        with transaction(self._engine) as db:
            cursor = db.get(CursorRow, sub.name)
            after = 0 if cursor is None else cursor.fact_id
            facts = facts_after(db, after, limit=1)
            if not facts:
                return False
            (fact,) = facts
            sub.handle(db, fact)
            if cursor is None:
                db.add(CursorRow(subscriber=sub.name, fact_id=fact.id))
            else:
                cursor.fact_id = fact.id
            return True

    async def run(self) -> None:
        """Run every subscriber until cancelled."""
        async with asyncio.TaskGroup() as group:
            for sub in self.subscribers:
                group.create_task(self._run_one(sub))

    async def _run_one(self, sub: Subscriber) -> None:
        generation = self._bus.generation
        while True:
            try:
                await asyncio.to_thread(self.catch_up, sub)
            except Exception as exc:
                logger.exception("subscriber %s stopped", sub.name)
                self.stopped[sub.name] = str(exc)
                self.failed.set()
                return
            generation = await self._bus.wait(generation)
