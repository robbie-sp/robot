import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from sqlalchemy import func, select

from core.db import transaction
from core.history.log import facts_after
from core.history.models import CursorRow, FactRow

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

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


@dataclass(frozen=True)
class Stopped:
    """Why a subscriber stopped: the error its handler raised on Fact `fact_id`."""

    error: str
    fact_id: int


class SubscriberRunner:
    """Feeds the log to each subscriber from its cursor, one transaction per Fact.

    A Fact's transaction is immediate, so its reaction sees one state of the
    log: a Fact committed elsewhere cannot appear between two of its reads.

    A subscriber that raises stops at that Fact: it is recorded in `stopped`,
    the Bus is woken, `on_stop` is called (from the thread that handled the Fact)
    and Core runs on without it until it is resumed or Core restarts.
    """

    def __init__(
        self,
        engine: Engine,
        bus: Bus,
        subscribers: Sequence[Subscriber],
        on_stop: Callable[[], None] | None = None,
    ) -> None:
        self._engine = engine
        self._bus = bus
        self.subscribers = subscribers
        self.stopped: dict[str, Stopped] = {}
        self._on_stop = on_stop
        self._loop: asyncio.AbstractEventLoop | None = None
        self._group: asyncio.TaskGroup | None = None

    def catch_up(self, sub: Subscriber) -> int:
        """Handle every Fact after `sub`'s cursor; return how many were handled."""
        handled = 0
        while self._handle_next(sub):
            handled += 1
            self._bus.wake()
        return handled

    def catch_up_all(self) -> None:
        """Bring every subscriber up to date once; one that fails is stopped."""
        for sub in self.subscribers:
            self._catch_up_or_stop(sub)

    def caught_up(self, db: Session) -> bool:
        """Whether every subscriber not stopped has handled the newest Fact."""
        newest = db.scalars(select(func.max(FactRow.id))).one()
        if newest is None:
            return True
        cursors = {row.subscriber: row.fact_id for row in db.scalars(select(CursorRow))}
        return all(
            cursors.get(sub.name) == newest
            for sub in self.subscribers
            if sub.name not in self.stopped
        )

    def _catch_up_or_stop(self, sub: Subscriber) -> bool:
        """Catch `sub` up; on failure record it stopped and return False."""
        try:
            self.catch_up(sub)
        except Exception as exc:
            logger.exception("subscriber %s stopped", sub.name)
            self.stopped[sub.name] = Stopped(
                error=str(exc), fact_id=self._next_fact_id(sub)
            )
            self._bus.wake()
            if self._on_stop is not None:
                self._on_stop()
            return False
        return True

    def _next_fact_id(self, sub: Subscriber) -> int:
        """Return the id of the Fact after `sub`'s cursor: the one it failed on."""
        with transaction(self._engine) as db:
            cursor = db.get(CursorRow, sub.name)
            (fact,) = facts_after(db, 0 if cursor is None else cursor.fact_id, limit=1)
            return fact.id

    def _handle_next(self, sub: Subscriber) -> bool:
        with transaction(self._engine, immediate=True) as db:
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
        """Run every subscriber not stopped until cancelled.

        The task group stays open after every subscriber has stopped, so a
        resumed subscriber's loop can join it.
        """
        async with asyncio.TaskGroup() as group:
            self._loop = asyncio.get_running_loop()
            self._group = group
            for sub in self.subscribers:
                if sub.name not in self.stopped:
                    group.create_task(self._run_one(sub))
            await asyncio.Event().wait()

    def resume(self, name: str) -> None:
        """Run the stopped subscriber `name` again from its cursor.

        Callable from any thread while `run` runs; its loop is started on
        `run`'s event loop.
        """
        if self._loop is None or self._group is None:
            msg = f"cannot resume {name}: the subscribers are not running"
            raise RuntimeError(msg)
        (sub,) = [sub for sub in self.subscribers if sub.name == name]
        del self.stopped[name]
        self._loop.call_soon_threadsafe(self._group.create_task, self._run_one(sub))

    async def _run_one(self, sub: Subscriber) -> None:
        generation = self._bus.generation
        while await asyncio.to_thread(self._catch_up_or_stop, sub):
            generation = await self._bus.wait(generation)
