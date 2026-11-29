from typing import TYPE_CHECKING

from core.sources.models import OriginatorRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.sources.facts import TrustLevel

GITHUB_CHANNEL = "github"


def trust_level(
    db: Session, channel: str, originator: str, *, verified: bool
) -> TrustLevel:
    """Return an originator's trust level: Unknown unless verified and listed."""
    if not verified:
        return "unknown"
    row = db.get(OriginatorRow, (channel, originator))
    return "unknown" if row is None else row.trust_level


def seed_owner(db: Session, login: str) -> None:
    """List the owner's GitHub login as Internal, unless it is already listed."""
    if db.get(OriginatorRow, (GITHUB_CHANNEL, login)) is None:
        db.add(
            OriginatorRow(
                channel=GITHUB_CHANNEL, originator=login, trust_level="internal"
            )
        )
        db.flush()
