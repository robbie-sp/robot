"""core: Note templates: `why`, `exact_action` and `envelope`; the four kinds

Revision ID: 0004_note_templates
Revises: 0003_sources_trust
Create Date: 2026-12-20
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0004_note_templates"
down_revision: str | None = "0003_sources_trust"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("notes", sa.Column("why", sa.String(), nullable=True))
    op.add_column("notes", sa.Column("exact_action", sa.String(), nullable=True))
    op.add_column("notes", sa.Column("envelope", sa.JSON(), nullable=True))
    op.execute("UPDATE notes SET kind = 'question' WHERE kind = 'steer'")
    op.execute("UPDATE notes SET kind = 'decide' WHERE kind = 'authorise'")
    op.execute("UPDATE notes SET kind = 'info' WHERE kind = 'do'")


def downgrade() -> None:
    op.execute("UPDATE notes SET kind = 'steer' WHERE kind = 'question'")
    with op.batch_alter_table("notes") as batch:
        batch.drop_column("envelope")
        batch.drop_column("exact_action")
        batch.drop_column("why")
