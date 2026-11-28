"""The owner's escape hatch for a subscriber stopped on a Fact it cannot handle."""

from typing import TYPE_CHECKING

from sqlalchemy import event

from core.history.facts import FactPayload
from core.history.log import append, ctx_of
from core.history.models import CursorRow
from core.route import Request

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history.models import FactRow
    from core.history.subscribers import SubscriberRunner
    from core.route import Router

HISTORY_PRINCIPAL = "core:history"


class SubscriberSkipRequested(Request):
    """The owner asks a subscriber stopped on Fact `fact_id` to skip it and go on."""

    subscriber: str
    fact_id: int


class SubscriberSkipped(FactPayload):
    """A subscriber skipped the Fact it stopped on, with the error it raised there."""

    subscriber: str
    fact_id: int
    error: str


class SubscriberNotStoppedAt(ValueError):  # noqa: N818
    """The subscriber is not stopped at the Fact a skip names."""


def register(router: Router, runner: SubscriberRunner) -> None:
    """Register the handler that skips the Fact a subscriber of `runner` stopped on.

    The handler moves the cursor past the Fact; once the Request commits the
    subscriber resumes.
    """

    def skip(db: Session, row: FactRow, request: Request) -> None:
        if not isinstance(request, SubscriberSkipRequested):
            msg = f"expected SubscriberSkipRequested, got {type(request).__name__}"
            raise TypeError(msg)
        name = request.subscriber
        stopped = runner.stopped.get(name)
        if stopped is None:
            msg = f"{name} is not stopped"
            raise SubscriberNotStoppedAt(msg)
        if stopped.fact_id != request.fact_id:
            msg = f"{name} stopped at Fact {stopped.fact_id}, not {request.fact_id}"
            raise SubscriberNotStoppedAt(msg)
        append(
            db,
            SubscriberSkipped(
                subscriber=name, fact_id=request.fact_id, error=stopped.error
            ),
            ctx_of(row, HISTORY_PRINCIPAL, request_id=row.id),
        )
        cursor = db.get(CursorRow, name)
        if cursor is None:
            db.add(CursorRow(subscriber=name, fact_id=request.fact_id))
        else:
            cursor.fact_id = request.fact_id
        event.listen(db, "after_commit", lambda _db: runner.resume(name), once=True)

    router.register(SubscriberSkipRequested, skip)
