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
