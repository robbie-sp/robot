from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base


class AppRow(Base):
    """An installed app: its lifecycle and the hash of its manifest."""

    __tablename__ = "apps"

    name: Mapped[str] = mapped_column(String, primary_key=True)
    lifecycle: Mapped[str] = mapped_column(String)
    manifest_hash: Mapped[str] = mapped_column(String)
