"""core: Projects have a `rank`; the active ones are ranked oldest first

Revision ID: 0005_project_rank
Revises: 0004_note_templates
Create Date: 2026-12-30
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0005_project_rank"
down_revision: str | None = "0004_note_templates"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("rank", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE projects SET rank = (SELECT count(*) FROM projects AS older "
        "WHERE older.state = 'active' AND older.id <= projects.id) "
        "WHERE state = 'active'"
    )


def downgrade() -> None:
    with op.batch_alter_table("projects") as batch:
        batch.drop_column("rank")
