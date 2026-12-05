from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, Session, mapped_column

from core.db import Base
from core.history import FactRow, register_projector
from core.policy import TrustLevel  # noqa: TC001  (SQLAlchemy evaluates annotations)
from core.sources.facts import ItemArrived, ItemsHandled


class ItemRow(Base):
    """An item that arrived on a channel, keyed on the channel and its own id."""

    __tablename__ = "items"
    __table_args__ = (UniqueConstraint("channel", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    channel: Mapped[str] = mapped_column(String)
    external_id: Mapped[str] = mapped_column(String)
    originator: Mapped[str] = mapped_column(String)
    verified: Mapped[bool]
    trust_level: Mapped[TrustLevel] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    project_id: Mapped[int | None]
    task_id: Mapped[int | None]
    body: Mapped[str] = mapped_column(String)
    url: Mapped[str] = mapped_column(String)
    path: Mapped[str | None] = mapped_column(String)
    line: Mapped[int | None]
    handled: Mapped[bool]


def _item_arrived(db: Session, row: FactRow, payload: ItemArrived) -> None:
    db.add(
        ItemRow(
            id=row.id,
            channel=payload.channel,
            external_id=payload.external_id,
            originator=payload.originator,
            verified=payload.verified,
            trust_level=payload.trust_level,
            kind=payload.kind,
            project_id=payload.project_id,
            task_id=payload.task_id,
            body=payload.body,
            url=payload.url,
            path=payload.path,
            line=payload.line,
            handled=payload.handled,
        )
    )


def _items_handled(db: Session, _row: FactRow, payload: ItemsHandled) -> None:
    for item_id in payload.item_ids:
        db.get_one(ItemRow, item_id).handled = True


register_projector(ItemArrived, _item_arrived)
register_projector(ItemsHandled, _items_handled)
