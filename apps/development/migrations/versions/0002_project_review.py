"""development: the closing Task type becomes project_review

Revision ID: 0002_project_review
Revises: 0001_development
Create Date: 2026-12-02
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0002_project_review"
down_revision: str | None = "0001_development"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RENAME = "UPDATE tasks SET task_type = :to WHERE task_type = :from_"


def upgrade() -> None:
    op.execute(sa.text(RENAME).bindparams(to="project_review", from_="cleanup"))


def downgrade() -> None:
    op.execute(sa.text(RENAME).bindparams(to="cleanup", from_="project_review"))
