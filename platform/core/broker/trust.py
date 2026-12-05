"""The trust of a Session: the lowest level among the items it read.

The level is held in History as `SessionTrustLowered` Facts, so it survives a
restart and can be audited. Trust is assigned by Sources; this only reads it.
"""

from typing import TYPE_CHECKING, cast, get_args

from sqlalchemy import select

from core.broker.facts import SessionTrustLowered
from core.history import FactRow, append
from core.policy import TrustLevel, lowest

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.broker.session import BrokerSession

_LEVELS = frozenset(get_args(TrustLevel.__value__))


def level_of(value: object) -> TrustLevel:
    """Return `value` as a level; anything that is not one counts as Unknown."""
    return cast("TrustLevel", value) if value in _LEVELS else "unknown"


def session_trust(db: Session, session_id: int) -> TrustLevel:
    """Return the Session's level: Internal until it reads something less trusted."""
    latest = db.scalars(
        select(FactRow.payload["level"].as_string())
        .where(
            FactRow.type == "SessionTrustLowered",
            FactRow.payload["session_id"].as_integer() == session_id,
        )
        .order_by(FactRow.id.desc())
    ).first()
    return "internal" if latest is None else level_of(latest)


def note_read(
    db: Session, session: BrokerSession, item_id: int, level: TrustLevel
) -> None:
    """Record a read; append a Fact only when it lowers the Session's level."""
    previous = session_trust(db, session.session_id)
    if lowest(previous, level) == previous:
        return
    append(
        db,
        SessionTrustLowered(
            session_id=session.session_id,
            level=level,
            previous=previous,
            item_id=item_id,
        ),
        session.context(),
    )
