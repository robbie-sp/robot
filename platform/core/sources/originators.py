"""The owner's one way to raise an originator's trust: list it as Trusted.

Only the owner makes the Request, by answering a Note that carries it. It never
lowers an originator and never grants Internal: only seeding makes one Internal.
"""

from typing import TYPE_CHECKING, Literal

from core.history import FactPayload, append, ctx_of, register_projector
from core.policy import OriginatorRow
from core.route import Request
from core.sources.sweep import SOURCES_PRINCIPAL

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactRow


class OriginatorTrustRequested(Request):
    """The owner lists an originator as Trusted on a channel."""

    channel: str
    originator: str
    level: Literal["trusted"]


class OriginatorTrusted(FactPayload):
    """An originator was listed as Trusted."""

    channel: str
    originator: str
    level: Literal["trusted"]


def trust_originator(db: Session, row: FactRow, request: Request) -> None:
    """List the originator as Trusted unless it is already Trusted or Internal."""
    if not isinstance(request, OriginatorTrustRequested):
        msg = f"expected OriginatorTrustRequested, got {type(request).__name__}"
        raise TypeError(msg)
    listed = db.get(OriginatorRow, (request.channel, request.originator))
    if listed is not None and listed.trust_level != "unknown":
        return
    append(
        db,
        OriginatorTrusted(
            channel=request.channel, originator=request.originator, level="trusted"
        ),
        ctx_of(row, SOURCES_PRINCIPAL, request_id=row.id),
    )


def _trusted(db: Session, _row: FactRow, payload: OriginatorTrusted) -> None:
    listed = db.get(OriginatorRow, (payload.channel, payload.originator))
    if listed is None:
        db.add(
            OriginatorRow(
                channel=payload.channel,
                originator=payload.originator,
                trust_level=payload.level,
            )
        )
    else:
        listed.trust_level = payload.level


register_projector(OriginatorTrusted, _trusted)
