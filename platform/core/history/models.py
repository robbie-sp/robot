from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Dialect, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from core.db import Base


class UtcDateTime(TypeDecorator[datetime]):
    """A timestamp stored as UTC and always read back timezone-aware."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,  # noqa: ARG002
    ) -> datetime | None:
        """Convert to UTC, refusing a naive datetime."""
        if value is not None and value.utcoffset() is None:
            msg = "naive datetime: timestamps must be timezone-aware"
            raise ValueError(msg)
        return value if value is None else value.astimezone(UTC)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,  # noqa: ARG002
    ) -> datetime | None:
        """Mark the stored (UTC) value timezone-aware."""
        return value if value is None else value.replace(tzinfo=UTC)


class FactRow(Base):
    """One entry in the append-only log; database triggers reject UPDATE and DELETE."""

    __tablename__ = "facts"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String)
    at: Mapped[datetime] = mapped_column(UtcDateTime)
    principal: Mapped[str] = mapped_column(String)
    app: Mapped[str | None] = mapped_column(String)
    project_id: Mapped[int | None]
    task_id: Mapped[int | None]
    step_id: Mapped[int | None]
    request_id: Mapped[int | None]
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)


class CursorRow(Base):
    """The last Fact each subscriber has handled."""

    __tablename__ = "cursors"

    subscriber: Mapped[str] = mapped_column(String, primary_key=True)
    fact_id: Mapped[int]
