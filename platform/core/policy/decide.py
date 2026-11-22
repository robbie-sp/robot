from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from core.policy.autonomy import Level, level
from core.policy.scope import ScopeDenied, in_scope

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


class Decision(BaseModel):
    """Whether a Request goes ahead or is held, and the level that decided it."""

    outcome: Literal["allow", "hold"]
    level: Level | None


class Policy:
    """Capability scope first, then autonomy for a Request that names a gate."""

    def decide(
        self,
        db: Session,
        principal: str,
        app: str | None,
        request_type: str,
        gate: str | None,
    ) -> Decision:
        """Decide a Request; raises `ScopeDenied` when `principal` may not make it."""
        if not in_scope(principal, request_type):
            msg = f"{principal} may not make {request_type}"
            raise ScopeDenied(msg)
        if principal == "owner" or gate is None:
            return Decision(outcome="allow", level=None)
        if app is None:
            msg = f"{request_type} names gate {gate} but has no app"
            raise ValueError(msg)
        current = level(db, app, gate)
        return Decision(
            outcome="hold" if current == "always_ask" else "allow", level=current
        )
