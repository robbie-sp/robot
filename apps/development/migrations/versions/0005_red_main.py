"""development: red and green of each repository's base branch

Revision ID: 0005_red_main
Revises: 0004_stacking
Create Date: 2026-12-31
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0005_red_main"
down_revision: str | None = "0004_stacking"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dev_repositories",
        sa.Column("repo", sa.String(), nullable=False),
        sa.Column("branch", sa.String(), nullable=False),
        sa.Column("red", sa.Boolean(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("repo", "branch"),
    )


def downgrade() -> None:
    op.drop_table("dev_repositories")
