from typing import Literal

from core.history import FactPayload
from core.route import Request

type TrustLevel = Literal["internal", "trusted", "unknown"]
type ItemKind = Literal[
    "pr_comment", "review_comment", "review", "pr_merged", "pr_closed"
]


class SweepRequested(Request):
    """Read every open pull request for new items."""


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
