from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from core.policy.autonomy import Level, level
from core.policy.scope import ScopeDenied, in_scope
from core.policy.trust import TrustLevel, meets, threshold

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


class Decision(BaseModel):
    """Whether a Request goes ahead or is held, and the level that decided it."""

    outcome: Literal["allow", "hold"]
    level: Level | None
    below_trust: bool = False


class Policy:
    """Capability scope, then the gate's autonomy, then trust; either may hold."""

    def decide(  # noqa: PLR0913 (the Request's whole context)
        self,
        db: Session,
        principal: str,
        app: str | None,
        request_type: str,
        gate: str | None,
        *,
        source_trust: TrustLevel | None = None,
        task_type: str | None = None,
        approved: bool = False,
    ) -> Decision:
        """Decide a Request; raises `ScopeDenied` when `principal` may not make it.

        A Request resting on material below the app's threshold (the Task type's,
        if it has one) is held for trust. The owner and a Request with no
        `source_trust` are never held for trust. With `approved`, the owner has
        approved this already at `gate`, so the gate does not hold it again.
        """
        if not in_scope(principal, request_type):
            msg = f"{principal} may not make {request_type}"
            raise ScopeDenied(msg)
        if principal == "owner":
            return Decision(outcome="allow", level=None)
        if gate is not None and app is None:
            msg = f"{request_type} names gate {gate} but has no app"
            raise ValueError(msg)
        current = None if gate is None or app is None else level(db, app, gate)
        below_trust = (
            source_trust is not None
            and app is not None
            and not meets(source_trust, threshold(db, app, task_type))
        )
        return Decision(
            outcome="hold"
            if (current == "always_ask" and not approved) or below_trust
            else "allow",
            level=current,
            below_trust=below_trust,
        )
