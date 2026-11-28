from typing import Literal, Self

from pydantic import PrivateAttr

from core.history import FactPayload
from core.route import Request
from core.sources.readers.github import PrRead  # noqa: TC001 (private attr type)

type TrustLevel = Literal["internal", "trusted", "unknown"]
type ItemKind = Literal[
    "pr_comment", "review_comment", "review", "pr_merged", "pr_closed"
]


class SweepRequested(Request):
    """Read every open pull request for new items.

    The route's validator reads GitHub before the transaction writes and keeps
    what it read on this object, unlogged: the `ItemArrived` Facts record it.
    """

    _reads: list[PrRead] | None = PrivateAttr(default=None)

    def with_reads(self, reads: list[PrRead]) -> Self:
        """Return a copy carrying what the open pull requests held."""
        copy = self.model_copy()
        copy._reads = reads  # noqa: SLF001 (a copy of this class)
        return copy

    @property
    def reads(self) -> list[PrRead] | None:
        """What the open pull requests held, if read before routing."""
        return self._reads


class ItemsMarkHandledRequested(Request):
    """Mark items handled, once the Manager has acted on them."""

    item_ids: list[int]


class ItemArrived(FactPayload):
    """An item arrived; its id is this Fact's id, so the payload omits it."""

    channel: str
    kind: ItemKind
    external_id: str
    project_id: int
    task_id: int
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
