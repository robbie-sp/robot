from typing import TYPE_CHECKING

from core.broker.facts import (
    DeliverableStaged,
    DeliverableStageRequested,
    DomainRequestPublished,
    DomainRequestPublishRequested,
)
from core.history import FactRow, append, ctx_of

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core.route import Request, Router

BROKER_PRINCIPAL = "core:broker"


def _publish(db: Session, row: FactRow, request: Request) -> None:
    if not isinstance(request, DomainRequestPublishRequested):
        msg = f"expected DomainRequestPublishRequested, got {type(request).__name__}"
        raise TypeError(msg)
    append(
        db,
        DomainRequestPublished(need=request.need, content=request.content),
        ctx_of(row, BROKER_PRINCIPAL, request_id=row.id),
    )


def _stage_handler(runtime_dir: Path) -> Callable[[Session, FactRow, Request], None]:
    def stage(db: Session, row: FactRow, request: Request) -> None:
        if not isinstance(request, DeliverableStageRequested):
            msg = f"expected DeliverableStageRequested, got {type(request).__name__}"
            raise TypeError(msg)
        directory = runtime_dir / "artifacts" / "deliverables" / str(row.id)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "body.md"
        path.write_text(request.body)
        append(
            db,
            DeliverableStaged(
                kind=request.kind,
                title=request.title,
                gate=request.gate_name,
                artifact_path=str(path),
            ),
            ctx_of(row, BROKER_PRINCIPAL, request_id=row.id),
        )

    return stage


def register(router: Router, runtime_dir: Path) -> None:
    """Register the broker's Request handlers, which record and nothing more."""
    router.register(DomainRequestPublishRequested, _publish)
    router.register(DeliverableStageRequested, _stage_handler(runtime_dir))
