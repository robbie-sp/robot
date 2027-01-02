"""development: how far a stacked branch has got is read from git, not recorded

Revision ID: 0006_drop_base_sha
Revises: 0005_red_main
Create Date: 2027-01-02
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0006_drop_base_sha"
down_revision: str | None = "0005_red_main"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("dev_tasks") as batch:
        batch.drop_column("base_sha")


def downgrade() -> None:
    with op.batch_alter_table("dev_tasks") as batch:
        batch.add_column(sa.Column("base_sha", sa.String(), nullable=True))
