from typing import TYPE_CHECKING, Literal, cast

from sqlalchemy import select

from core.policy.models import AutonomyRow

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

type Level = Literal["always_ask", "act_and_report", "act_silently"]

PINNED_GATES = frozenset({"merge_platform_pr"})


class PolicyRefused(Exception):  # noqa: N818
    """Policy refuses to set this autonomy level."""


def has_verification_set(app: str, gate: str) -> bool:  # noqa: ARG001
    """Whether `gate` has a verification set; none does in v1."""
    return False


def seed(db: Session, app: str, defaults: Mapping[str, Level]) -> None:
    """Insert the missing autonomy rows; existing rows are left as they are.

    A pinned gate, or one without a verification set, is seeded at
    `always_ask` whatever its default.
    """
    existing = set(db.scalars(select(AutonomyRow.gate).where(AutonomyRow.app == app)))
    for gate, default in defaults.items():
        if gate in existing:
            continue
        pinned = gate in PINNED_GATES
        floored = pinned or not has_verification_set(app, gate)
        db.add(
            AutonomyRow(
                app=app,
                gate=gate,
                level="always_ask" if floored else default,
                pinned=pinned,
            )
        )
    db.flush()


def _row(db: Session, app: str, gate: str) -> AutonomyRow:
    return db.execute(
        select(AutonomyRow).where(AutonomyRow.app == app, AutonomyRow.gate == gate)
    ).scalar_one()


def level(db: Session, app: str, gate: str) -> Level:
    """Return the autonomy level of `gate` in `app`."""
    return cast("Level", _row(db, app, gate).level)


def set_level(db: Session, app: str, gate: str, new_level: Level) -> None:
    """Change a level, refusing a pinned row or a raise without a verification set."""
    row = _row(db, app, gate)
    if new_level != "always_ask":
        if row.pinned:
            msg = f"{app}/{gate} is pinned at always_ask"
            raise PolicyRefused(msg)
        if not has_verification_set(app, gate):
            msg = f"{app}/{gate} has no verification set; it stays at always_ask"
            raise PolicyRefused(msg)
    row.level = new_level
    db.flush()
