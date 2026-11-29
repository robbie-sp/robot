import asyncio
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from core.db import transaction
from core.history import FactContext
from core.sources.facts import SweepRequested
from core.sources.sweep import SOURCES_PRINCIPAL

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from core.history import Bus
    from core.route import Router
    from core.sources.health import SweepHealth
    from core.sources.readers import Reader

logger = logging.getLogger(__name__)


class SweepSchedule:
    """Submits `SweepRequested` every `minutes`, only while a reader is due.

    A tick that fails is recorded as a failed sweep in `health`; the sweep's
    handler records the rest.
    """

    def __init__(  # noqa: PLR0913, PLR0917
        self,
        engine: Engine,
        bus: Bus,
        router: Router,
        minutes: int,
        readers: Sequence[Reader],
        health: SweepHealth,
    ) -> None:
        self._engine = engine
        self._bus = bus
        self._router = router
        self._minutes = minutes
        self._readers = readers
        self._health = health

    def tick(self, db: Session) -> bool:
        """Submit a sweep if any reader is due; return whether it did."""
        if not any(reader.due(db) for reader in self._readers):
            return False
        self._router.submit(
            db, SweepRequested(), FactContext(principal=SOURCES_PRINCIPAL)
        )
        return True

    def _tick_in_transaction(self) -> None:
        """Tick in a transaction of its own; a failure is logged, not raised.

        The next tick retries, so no channel or database error stops Core.
        """
        try:
            with transaction(self._engine, self._bus) as db:
                self.tick(db)
        except Exception as exc:
            logger.exception("sweep tick failed; the next tick retries")
            self._health.record([str(exc)], datetime.now(UTC))

    async def run(self) -> None:
        """Tick, then sleep, until cancelled."""
        while True:
            await asyncio.to_thread(self._tick_in_transaction)
            await asyncio.sleep(self._minutes * 60)
