from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base


class AutonomyRow(Base):
    """How far Core may act without asking, per app and gate."""

    __tablename__ = "autonomy"

    app: Mapped[str] = mapped_column(String, primary_key=True)
    gate: Mapped[str] = mapped_column(String, primary_key=True)
    level: Mapped[str] = mapped_column(String)
    pinned: Mapped[bool]


class OriginatorRow(Base):
    """A listed originator's trust level; an unlisted originator is Unknown."""

    __tablename__ = "originators"

    channel: Mapped[str] = mapped_column(String, primary_key=True)
    originator: Mapped[str] = mapped_column(String, primary_key=True)
    trust_level: Mapped[str] = mapped_column(String)


class TrustThresholdRow(Base):
    """The lowest trust level a reaction may rest on without the owner.

    One row per app (`task_type` empty) and optionally one per Task type.
    """

    __tablename__ = "trust_thresholds"

    app: Mapped[str] = mapped_column(String, primary_key=True)
    task_type: Mapped[str] = mapped_column(String, primary_key=True)
    level: Mapped[str] = mapped_column(String)
