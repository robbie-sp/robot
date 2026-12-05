"""core: items keyed by channel and id; the trust_thresholds table

Revision ID: 0003_sources_trust
Revises: 0002_triggers
Create Date: 2026-12-06
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0003_sources_trust"
down_revision: str | None = "0002_triggers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = (
    "id, channel, external_id, originator, verified, trust_level, kind, "
    "project_id, task_id, body, url, path, line, handled"
)


def _items_table(name: str, unique: tuple[str, ...]) -> None:
    op.create_table(
        name,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(), nullable=False),
        sa.Column("external_id", sa.String(), nullable=False),
        sa.Column("originator", sa.String(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("trust_level", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("path", sa.String(), nullable=True),
        sa.Column("line", sa.Integer(), nullable=True),
        sa.Column("handled", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(*unique),
    )


def _rekey_items(unique: tuple[str, ...]) -> None:
    """Rebuild `items` with a different unique key, keeping its rows."""
    op.rename_table("items", "items_old")
    _items_table("items", unique)
    op.execute(
        f"INSERT INTO items ({COLUMNS}) SELECT {COLUMNS} FROM items_old"  # noqa: S608
    )
    op.drop_table("items_old")


def upgrade() -> None:
    _rekey_items(("channel", "external_id"))
    op.create_table(
        "trust_thresholds",
        sa.Column("app", sa.String(), nullable=False),
        sa.Column("task_type", sa.String(), nullable=False),
        sa.Column("level", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("app", "task_type"),
    )


def downgrade() -> None:
    op.drop_table("trust_thresholds")
    _rekey_items(("external_id",))
