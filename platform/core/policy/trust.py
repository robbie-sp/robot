from typing import TYPE_CHECKING, Literal, cast

from sqlalchemy import select

from core.policy.models import OriginatorRow, TrustThresholdRow

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

type TrustLevel = Literal["internal", "trusted", "unknown"]

GITHUB_CHANNEL = "github"
_RANK: dict[TrustLevel, int] = {"unknown": 0, "trusted": 1, "internal": 2}
_APP_DEFAULT = ""


def trust_level(
    db: Session, channel: str, originator: str, *, verified: bool
) -> TrustLevel:
    """Return an originator's trust level: Unknown unless verified and listed."""
    if not verified:
        return "unknown"
    row = db.get(OriginatorRow, (channel, originator))
    return "unknown" if row is None else cast("TrustLevel", row.trust_level)


def seed_owner(db: Session, login: str) -> None:
    """List the owner's GitHub login as Internal, unless it is already listed."""
    if db.get(OriginatorRow, (GITHUB_CHANNEL, login)) is None:
        db.add(
            OriginatorRow(
                channel=GITHUB_CHANNEL, originator=login, trust_level="internal"
            )
        )
        db.flush()


def meets(level: TrustLevel, threshold: TrustLevel) -> bool:
    """Whether `level` is at least `threshold` (Internal > Trusted > Unknown)."""
    return _RANK[level] >= _RANK[threshold]


def lowest(a: TrustLevel, b: TrustLevel) -> TrustLevel:
    """Return the less trusted of two levels."""
    return a if _RANK[a] <= _RANK[b] else b


def seed_thresholds(
    db: Session,
    app: str,
    default: TrustLevel,
    by_task_type: Mapping[str, TrustLevel],
) -> None:
    """Insert the missing threshold rows; existing rows are left as they are."""
    wanted = {_APP_DEFAULT: default, **by_task_type}
    existing = set(
        db.scalars(
            select(TrustThresholdRow.task_type).where(TrustThresholdRow.app == app)
        )
    )
    for task_type, level in wanted.items():
        if task_type not in existing:
            db.add(TrustThresholdRow(app=app, task_type=task_type, level=level))
    db.flush()


def threshold(db: Session, app: str, task_type: str | None = None) -> TrustLevel:
    """Return the Task type's threshold, else the app's; Internal if neither."""
    for key in (task_type, _APP_DEFAULT):
        if key is None:
            continue
        row = db.get(TrustThresholdRow, (app, key))
        if row is not None:
            return cast("TrustLevel", row.level)
    return "internal"
