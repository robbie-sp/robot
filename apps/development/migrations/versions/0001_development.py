"""development: Development's tables

Revision ID: 0001_development
Revises:
Create Date: 2026-11-28
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0001_development"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("development",)
depends_on: str | Sequence[str] | None = "0001_core"


def upgrade() -> None:
    op.create_table(
        "dev_projects",
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("repo", sa.String(), nullable=False),
        sa.Column("base_branch", sa.String(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
        ),
        sa.PrimaryKeyConstraint("project_id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "dev_tasks",
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("branch", sa.String(), nullable=True),
        sa.Column("pr_number", sa.Integer(), nullable=True),
        sa.Column("pr_url", sa.String(), nullable=True),
        sa.Column("pr_state", sa.String(), nullable=True),
        sa.Column("plan_commit", sa.String(), nullable=True),
        sa.Column("validate_failures", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
        ),
        sa.PrimaryKeyConstraint("task_id"),
    )


def downgrade() -> None:
    op.drop_table("dev_tasks")
    op.drop_table("dev_projects")
