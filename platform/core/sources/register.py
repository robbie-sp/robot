from typing import TYPE_CHECKING

from core.history import append, ctx_of
from core.sources.facts import ItemsHandled, ItemsMarkHandledRequested, SweepRequested
from core.sources.originators import OriginatorTrustRequested, trust_originator
from core.sources.sweep import SOURCES_PRINCIPAL, read_all, record_items

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sqlalchemy.orm import Session

    from core.history import FactRow
    from core.route import Handler, Request, Router, Validator
    from core.services import Services
    from core.sources.readers import Reader


def _sweep_request(request: Request) -> SweepRequested:
    if not isinstance(request, SweepRequested):
        msg = f"expected SweepRequested, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def _make_read_before_writing(
    readers: Sequence[Reader], services: Services
) -> Validator:
    """Read every reader while the transaction has not yet written: no lock is held.

    A Request that already carries its reads (`run_sweep` read them) is left as is.
    """

    def read(db: Session, request: Request) -> Request:
        sweep_request = _sweep_request(request)
        if sweep_request.reads is not None:
            return sweep_request
        reads, errors = read_all(db, readers, services)
        return sweep_request.with_reads(reads, errors)

    return read


def _make_record_sweep(services: Services) -> Handler:
    """Record the items a sweep read; an all-app sweep also records its health."""

    def record_sweep(db: Session, row: FactRow, request: Request) -> None:
        sweep_request = _sweep_request(request)
        reads = sweep_request.reads
        if reads is None:
            msg = "SweepRequested reached its handler without its validator's reads"
            raise ValueError(msg)
        record_items(db, reads)
        if sweep_request.app is None:
            services.sweep_health.record(sweep_request.errors, row.at)

    return record_sweep


def _mark_handled(db: Session, row: FactRow, request: Request) -> None:
    if not isinstance(request, ItemsMarkHandledRequested):
        msg = f"expected ItemsMarkHandledRequested, got {type(request).__name__}"
        raise TypeError(msg)
    append(
        db,
        ItemsHandled(item_ids=request.item_ids),
        ctx_of(row, SOURCES_PRINCIPAL, request_id=row.id),
    )


def register(router: Router, readers: Sequence[Reader], services: Services) -> None:
    """Register the handlers that sweep `readers` and mark items handled."""
    router.register(
        SweepRequested,
        _make_record_sweep(services),
        validate=_make_read_before_writing(readers, services),
    )
    router.register(ItemsMarkHandledRequested, _mark_handled)
    router.register(OriginatorTrustRequested, trust_originator)
