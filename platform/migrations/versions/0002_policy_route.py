"""policy and route: autonomy and requests

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-22
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "autonomy",
        sa.Column("app", sa.String(), nullable=False),
        sa.Column("gate", sa.String(), nullable=False),
        sa.Column("level", sa.String(), nullable=False),
        sa.Column("pinned", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("app", "gate"),
    )
    op.create_table(
        "requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("principal", sa.String(), nullable=False),
        sa.Column("app", sa.String(), nullable=True),
        sa.Column("gate", sa.String(), nullable=True),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("note_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("requests")
    op.drop_table("autonomy")
