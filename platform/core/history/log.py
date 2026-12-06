from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db import owner_of, writing_as
from core.history.facts import FACT_TYPES, FactContext, FactPayload
from core.history.models import FactRow

type Projector[P: FactPayload] = Callable[[Session, FactRow, P], None]

_PROJECTORS: defaultdict[type[FactPayload], list[Projector[Any]]] = defaultdict(list)


def register_projector[P: FactPayload](payload_type: type[P], fn: Projector[P]) -> None:
    """Run `fn` inside every `append` of `payload_type`; call at import time."""
    _PROJECTORS[payload_type].append(fn)


def projector[P: FactPayload](
    payload_type: type[P],
) -> Callable[[Projector[P]], Projector[P]]:
    """Register the decorated function as a projector (decorator form)."""

    def register(fn: Projector[P]) -> Projector[P]:
        register_projector(payload_type, fn)
        return fn

    return register


def append(db: Session, payload: FactPayload, ctx: FactContext) -> FactRow:
    """Insert a Fact, flush, then run its projectors in registration order."""
    row = FactRow(
        type=type(payload).__name__,
        at=datetime.now(UTC),
        payload=payload.model_dump(mode="json"),
        **ctx.model_dump(),
    )
    db.add(row)
    db.flush()
    for fn in _PROJECTORS[type(payload)]:
        with writing_as(db, owner_of(fn)):
            fn(db, row, payload)
    return row


def payload_of(row: FactRow) -> FactPayload:
    """Rebuild the typed payload of a stored Fact."""
    return FACT_TYPES[row.type].model_validate(row.payload)


def facts_after(db: Session, fact_id: int, limit: int = 200) -> list[FactRow]:
    """Return the next `limit` Facts with id greater than `fact_id`, oldest first."""
    return list(
        db.scalars(
            select(FactRow)
            .where(FactRow.id > fact_id)
            .order_by(FactRow.id)
            .limit(limit)
        )
    )


def ctx_of(
    row: FactRow, principal: str, *, request_id: int | None = None
) -> FactContext:
    """Build a context for a follow-on Fact: `row`'s app, Project, Task and Step."""
    return FactContext(
        principal=principal,
        app=row.app,
        project_id=row.project_id,
        task_id=row.task_id,
        step_id=row.step_id,
        request_id=request_id,
    )
