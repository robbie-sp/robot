from typing import TYPE_CHECKING

from core.history import append, ctx_of
from core.sources.facts import ItemsHandled, ItemsMarkHandledRequested, SweepRequested
from core.sources.sweep import SOURCES_PRINCIPAL, sweep

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactRow
    from core.route import Handler, Request, Router
    from core.tools.github import GitHubTool


def _make_sweep_handler(tool: GitHubTool) -> Handler:
    def handle(db: Session, _row: FactRow, request: Request) -> None:
        if not isinstance(request, SweepRequested):
            msg = f"expected SweepRequested, got {type(request).__name__}"
            raise TypeError(msg)
        sweep(db, tool)

    return handle


def _mark_handled(db: Session, row: FactRow, request: Request) -> None:
    if not isinstance(request, ItemsMarkHandledRequested):
        msg = f"expected ItemsMarkHandledRequested, got {type(request).__name__}"
        raise TypeError(msg)
    append(
        db,
        ItemsHandled(item_ids=request.item_ids),
        ctx_of(row, SOURCES_PRINCIPAL, request_id=row.id),
    )


def register(router: Router, tool: GitHubTool) -> None:
    """Register the handlers that sweep GitHub and mark items handled."""
    router.register(SweepRequested, _make_sweep_handler(tool))
    router.register(ItemsMarkHandledRequested, _mark_handled)
