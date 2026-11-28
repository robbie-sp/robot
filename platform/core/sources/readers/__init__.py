"""Readers fetch from a channel and report each item's originator; never its trust.

Each app brings its own readers (`AppRuntime.readers`); Core sweeps them all.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.services import Services


@dataclass(frozen=True)
class RawItem:
    """An item as its reader found it, with no trust level."""

    external_id: str
    kind: str
    originator: str
    verified: bool
    body: str
    url: str
    path: str | None
    line: int | None


@dataclass(frozen=True)
class ItemBatch:
    """Items a reader found about one of an app's Tasks, Projects, or neither."""

    app: str
    project_id: int | None
    task_id: int | None
    items: list[RawItem]


class Reader(Protocol):
    """Reads one channel for an app's items."""

    channel: str

    def due(self, db: Session) -> bool:
        """Whether there is anything to read now."""
        ...

    def read(self, db: Session, services: Services) -> list[ItemBatch]:
        """Read the channel; called before the sweep's transaction writes."""
        ...
