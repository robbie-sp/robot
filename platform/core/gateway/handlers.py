from typing import TYPE_CHECKING

from core.gateway.facts import ModelUsageRecordRequested, ModelUsed
from core.gateway.pricing import cost_usd
from core.history import FactRow, append, ctx_of

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.route import Handler, Request, Router

GATEWAY_PRINCIPAL = "core:gateway"


def _record(prices: Mapping[str, Mapping[str, float]]) -> Handler:
    def record(db: Session, row: FactRow, request: Request) -> None:
        if not isinstance(request, ModelUsageRecordRequested):
            msg = f"expected ModelUsageRecordRequested, got {type(request).__name__}"
            raise TypeError(msg)
        cost = cost_usd(
            request.model,
            {
                "input": request.input_tokens,
                "output": request.output_tokens,
                "cache_read": request.cache_read_tokens,
                "cache_write": request.cache_write_tokens,
            },
            prices,
        )
        append(
            db,
            ModelUsed(
                session_id=request.session_id,
                model=request.model,
                input_tokens=request.input_tokens,
                output_tokens=request.output_tokens,
                cache_read_tokens=request.cache_read_tokens,
                cache_write_tokens=request.cache_write_tokens,
                cost_usd=cost,
                complete=request.complete,
            ),
            ctx_of(row, GATEWAY_PRINCIPAL, request_id=row.id),
        )

    return record


def register(router: Router, prices: Mapping[str, Mapping[str, float]]) -> None:
    """Register the gateway's Request handler, which records and nothing more."""
    router.register(ModelUsageRecordRequested, _record(prices))
