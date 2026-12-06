from typing import Self

from pydantic import PrivateAttr

from core.history import FactPayload
from core.policy import TrustLevel  # noqa: TC001  (pydantic evaluates field types)
from core.route import Request
from core.sources.readers import ItemBatch

type ChannelBatch = tuple[str, ItemBatch]


class SweepRequested(Request):
    """Read the readers of `app`, or every installed app's when `app` is None.

    The route's validator reads the channels before the transaction writes and
    keeps what it read on this object, unlogged: the `ItemArrived` Facts record
    it. Each batch is paired with the channel its reader reads. The errors of
    the reads that failed are kept alongside, for the sweep's health.
    """

    app: str | None = None

    _reads: list[ChannelBatch] | None = PrivateAttr(default=None)
    _errors: list[str] = PrivateAttr(default_factory=list)

    def with_reads(self, reads: list[ChannelBatch], errors: list[str]) -> Self:
        """Return a copy carrying what the readers found and how they failed."""
        copy = self.model_copy()
        copy._reads = reads  # noqa: SLF001 (a copy of this class)
        copy._errors = errors  # noqa: SLF001 (a copy of this class)
        return copy

    @property
    def reads(self) -> list[ChannelBatch] | None:
        """What the readers found, if read before routing."""
        return self._reads

    @property
    def errors(self) -> list[str]:
        """The errors of the reads that failed."""
        return self._errors


class ItemsMarkHandledRequested(Request):
    """Mark items handled, once the Manager has acted on them."""

    item_ids: list[int]


class ItemArrived(FactPayload):
    """An item arrived; its id is this Fact's id, so the payload omits it."""

    channel: str
    kind: str
    external_id: str
    project_id: int | None
    task_id: int | None
    originator: str
    verified: bool
    trust_level: TrustLevel
    body: str
    url: str
    path: str | None
    line: int | None
    handled: bool


class ItemsHandled(FactPayload):
    """Items were marked handled."""

    item_ids: list[int]
