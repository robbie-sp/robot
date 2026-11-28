import asyncio
import logging
from typing import TYPE_CHECKING

from core.db import transaction
from core.history import FactContext
from core.sources.facts import SweepRequested
from core.sources.sweep import SOURCES_PRINCIPAL, open_pr_tasks

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from core.history import Bus
    from core.route import Router

logger = logging.getLogger(__name__)


class SweepSchedule:
    """Submits `SweepRequested` every `minutes`, only while a Task has an open PR."""

    def __init__(self, engine: Engine, bus: Bus, router: Router, minutes: int) -> None:
        self._engine = engine
        self._bus = bus
        self._router = router
        self._minutes = minutes

    def tick(self, db: Session) -> bool:
        """Submit a sweep if any Task has an open PR; return whether it did."""
        if not open_pr_tasks(db):
            return False
        self._router.submit(
            db, SweepRequested(), FactContext(principal=SOURCES_PRINCIPAL)
        )
        return True

    def _tick_in_transaction(self) -> None:
        """Tick in a transaction of its own; a failure is logged, not raised.

        The next tick retries, so no GitHub or database error stops Core.
        """
        try:
            with transaction(self._engine, self._bus) as db:
                self.tick(db)
        except Exception:
            logger.exception("sweep tick failed; the next tick retries")

    async def run(self) -> None:
        """Tick, then sleep, until cancelled."""
        while True:
            await asyncio.to_thread(self._tick_in_transaction)
            await asyncio.sleep(self._minutes * 60)
