import asyncio
import logging
from typing import TYPE_CHECKING, Any, Protocol

from sqlalchemy import func, select

from core.db import transaction
from core.history import FactRow, facts_after

if TYPE_CHECKING:
    from sqlalchemy import Engine

    from core.history import Bus

logger = logging.getLogger(__name__)

HEALTH = {"type": "health"}


class Connection(Protocol):
    """A connected client that Fact messages are sent to."""

    async def send_json(self, data: Any) -> None:  # noqa: ANN401
        """Send one JSON message."""
        ...


class Notifier:
    """Tells every connected client about each new Fact, so it can refetch.

    Only Facts committed after the Notifier is created are announced. A change
    in Core's health, which no Fact records, is announced as `HEALTH`.
    """

    def __init__(self, engine: Engine, bus: Bus) -> None:
        self._engine = engine
        self._bus = bus
        self.connections: list[Connection] = []
        self._loop: asyncio.AbstractEventLoop | None = None
        self._health_broadcasts: set[asyncio.Task[None]] = set()
        with transaction(engine) as db:
            self._last_id = db.scalar(select(func.max(FactRow.id))) or 0

    def connect(self, connection: Connection) -> None:
        """Send future messages to `connection`."""
        self.connections.append(connection)

    def disconnect(self, connection: Connection) -> None:
        """Stop sending to `connection`."""
        if connection in self.connections:
            self.connections.remove(connection)

    def _new_messages(self) -> list[dict[str, Any]]:
        with transaction(self._engine) as db:
            rows = facts_after(db, self._last_id)
        if rows:
            self._last_id = rows[-1].id
        return [
            {
                "fact_type": row.type,
                "fact_id": row.id,
                "project_id": row.project_id,
                "task_id": row.task_id,
                "note_id": row.payload.get("note_id"),
            }
            for row in rows
        ]

    async def _broadcast(self, message: dict[str, Any]) -> None:
        connections = list(self.connections)
        results = await asyncio.gather(
            *(c.send_json(message) for c in connections), return_exceptions=True
        )
        for connection, result in zip(connections, results, strict=True):
            if isinstance(result, BaseException):
                logger.info("dropping a client whose socket failed: %r", result)
                self.disconnect(connection)

    async def broadcast_health(self) -> None:
        """Tell every client that Core's health changed, so it refetches it."""
        await self._broadcast(HEALTH)

    def health_changed(self) -> None:
        """Run `broadcast_health` on the Notifier's loop; callable from any thread.

        Before `run` starts no client can be connected, so there is no one to tell.
        """
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._start_health_broadcast)

    def _start_health_broadcast(self) -> None:
        task = asyncio.create_task(self.broadcast_health())
        self._health_broadcasts.add(task)
        task.add_done_callback(self._health_broadcasts.discard)

    async def run(self) -> None:
        """Broadcast each new Fact on every Bus wake, until cancelled."""
        self._loop = asyncio.get_running_loop()
        generation = self._bus.generation
        while True:
            while messages := await asyncio.to_thread(self._new_messages):
                for message in messages:
                    await self._broadcast(message)
            generation = await self._bus.wait(generation)
