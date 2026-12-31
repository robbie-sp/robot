from collections.abc import Callable
from typing import Literal

from sqlalchemy.orm import Session

from core.history import FactContext, FactRow, append, ctx_of, payload_of
from core.policy import SCOPE, Policy
from core.route.facts import (
    RequestAllowed,
    RequestApproved,
    RequestDeclined,
    RequestDone,
    RequestHeld,
    RequestWithdrawn,
)
from core.route.models import RequestRow
from core.route.requests import Request, RequestWithdrawRequested

ROUTE_PRINCIPAL = "core:route"
OWNER = "owner"

type Handler = Callable[[Session, FactRow, Request], None]
type Validator = Callable[[Session, Request], Request]


class RequestNotHeld(Exception):  # noqa: N818
    """The Request is not in the held state."""


class Router:
    """Decides each Request with Policy, logs it and dispatches to its handler.

    A handler that raises propagates; the caller's transaction rolls back.
    """

    def __init__(self, policy: Policy) -> None:
        self._policy = policy
        self._handlers: dict[type[Request], Handler] = {}
        self._validators: dict[type[Request], Validator] = {}

    def register(
        self,
        request_type: type[Request],
        handler: Handler,
        validate: Validator | None = None,
    ) -> None:
        """Register the one handler of a Request type; a duplicate raises.

        `validate`, if given, runs on each submitted Request before Policy
        decides and before anything is logged: it returns the Request to route
        (possibly normalised) or raises to reject it. It runs before `submit`
        writes, so slow reads there (GitHub) hold no SQLite write lock unless
        the caller's transaction has already written or is immediate (as a
        subscriber's is).
        """
        if request_type in self._handlers:
            msg = f"duplicate handler for {request_type.__name__}"
            raise ValueError(msg)
        self._handlers[request_type] = handler
        if validate is not None:
            self._validators[request_type] = validate

    def assert_complete(self) -> None:
        """Raise unless `SCOPE` and the registered handlers name the same types.

        Every Request type in `SCOPE` needs a handler, and every type with a
        handler needs a `SCOPE` entry.
        """
        registered = {request_type.__name__ for request_type in self._handlers}
        missing = sorted(set(SCOPE) - registered)
        if missing:
            msg = f"Request types without a handler: {', '.join(missing)}"
            raise ValueError(msg)
        unscoped = sorted(registered - set(SCOPE))
        if unscoped:
            msg = f"Request types without a scope: {', '.join(unscoped)}"
            raise ValueError(msg)

    def submit(
        self, db: Session, request: Request, ctx: FactContext
    ) -> Literal["allowed", "held"]:
        """Validate, check scope, log the Request and Policy's decision, dispatch.

        A held Request is not dispatched until the owner approves it.
        """
        validate = self._validators.get(type(request))
        if validate is not None:
            request = validate(db, request)
        request_type = type(request).__name__
        gate = request.gate()
        approved_request_id = request.approved_request_id()
        decision = self._policy.decide(
            db,
            ctx.principal,
            ctx.app,
            request_type,
            gate,
            source_trust=request.source_trust,
            task_type=request.reaction_task_type(),
            approved=approved_request_id is not None,
        )
        self._handler(request)
        row = append(db, request, ctx)
        decided_ctx = ctx_of(row, ROUTE_PRINCIPAL, request_id=row.id)
        if decision.outcome == "hold":
            if gate is None and not decision.below_trust:
                msg = f"{request_type} was held without a gate"
                raise ValueError(msg)
            append(
                db,
                RequestHeld(
                    request_id=row.id, gate=gate, below_trust=decision.below_trust
                ),
                decided_ctx,
            )
            return "held"
        append(
            db,
            RequestAllowed(
                request_id=row.id,
                gate=gate,
                level=decision.level,
                approved_request_id=approved_request_id,
            ),
            decided_ctx,
        )
        self._dispatch(db, row, request)
        return "allowed"

    def approve(self, db: Session, request_id: int) -> None:
        """Approve a held Request and dispatch it."""
        row, request = self._held(db, request_id)
        append(
            db,
            RequestApproved(request_id=request_id),
            ctx_of(row, OWNER, request_id=request_id),
        )
        self._dispatch(db, row, request)

    def decline(
        self, db: Session, request_id: int, response: str, text: str | None
    ) -> None:
        """Decline a held Request."""
        row, _ = self._held(db, request_id)
        append(
            db,
            RequestDeclined(request_id=request_id, response=response, text=text),
            ctx_of(row, OWNER, request_id=request_id),
        )

    def withdraw(self, db: Session, request_id: int, reason: str) -> None:
        """Withdraw a held Request."""
        row, _ = self._held(db, request_id)
        append(
            db,
            RequestWithdrawn(request_id=request_id, reason=reason),
            ctx_of(row, ROUTE_PRINCIPAL, request_id=request_id),
        )

    def _handler(self, request: Request) -> Handler:
        return self._handlers[type(request)]

    def _held(self, db: Session, request_id: int) -> tuple[FactRow, Request]:
        state = db.get_one(RequestRow, request_id).state
        if state != "held":
            msg = f"Request {request_id} is {state}, not held"
            raise RequestNotHeld(msg)
        row = db.get_one(FactRow, request_id)
        request = payload_of(row)
        if not isinstance(request, Request):
            msg = f"Fact {request_id} is a {row.type}, not a Request"
            raise TypeError(msg)
        return row, request

    def _dispatch(self, db: Session, row: FactRow, request: Request) -> None:
        self._handler(request)(db, row, request)
        append(
            db,
            RequestDone(request_id=row.id),
            ctx_of(row, ROUTE_PRINCIPAL, request_id=row.id),
        )


def register_route(router: Router) -> None:
    """Register the route's own handler: withdrawing a held Request."""

    def withdraw(db: Session, _row: FactRow, request: Request) -> None:
        if not isinstance(request, RequestWithdrawRequested):
            msg = f"expected RequestWithdrawRequested, got {type(request).__name__}"
            raise TypeError(msg)
        router.withdraw(db, request.request_id, request.reason)

    router.register(RequestWithdrawRequested, withdraw)
