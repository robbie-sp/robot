"""development: a Task may be built on the branch of the Task beneath it

Revision ID: 0004_stacking
Revises: 0003_documents
Create Date: 2026-12-12
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0004_stacking"
down_revision: str | None = "0003_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("dev_tasks") as batch:
        batch.add_column(sa.Column("base_task_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("base_sha", sa.String(), nullable=True))
        batch.create_foreign_key(
            "fk_dev_tasks_base_task_id", "tasks", ["base_task_id"], ["id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("dev_tasks") as batch:
        batch.drop_constraint("fk_dev_tasks_base_task_id", type_="foreignkey")
        batch.drop_column("base_sha")
        batch.drop_column("base_task_id")
