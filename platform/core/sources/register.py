from typing import TYPE_CHECKING

from core.history import append, ctx_of
from core.sources.facts import ItemsHandled, ItemsMarkHandledRequested, SweepRequested
from core.sources.sweep import (
    SOURCES_PRINCIPAL,
    read_open_prs,
    record_items,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactRow
    from core.route import Request, Router, Validator
    from core.tools.github import GitHubTool


def _sweep_request(request: Request) -> SweepRequested:
    if not isinstance(request, SweepRequested):
        msg = f"expected SweepRequested, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def _make_read_before_writing(tool: GitHubTool) -> Validator:
    """Read GitHub while the transaction has not yet written: no lock is held."""

    def read(db: Session, request: Request) -> Request:
        return _sweep_request(request).with_reads(read_open_prs(db, tool))

    return read


def _record_sweep(db: Session, _row: FactRow, request: Request) -> None:
    reads = _sweep_request(request).reads
    if reads is None:
        msg = "SweepRequested reached its handler without its validator's reads"
        raise ValueError(msg)
    record_items(db, reads)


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
    router.register(
        SweepRequested,
        _record_sweep,
        validate=_make_read_before_writing(tool),
    )
    router.register(ItemsMarkHandledRequested, _mark_handled)
