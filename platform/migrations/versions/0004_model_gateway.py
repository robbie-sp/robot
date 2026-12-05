"""core: a Session's model calls, tokens and cost from the gateway

Revision ID: 0004_model_gateway
Revises: 0003_sources_trust
Create Date: 2026-12-07
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0004_model_gateway"
down_revision: str | None = "0003_sources_trust"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(
            sa.Column("model_calls", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(
            sa.Column("model_tokens", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(
            sa.Column("model_cost_usd", sa.Double(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.drop_column("model_cost_usd")
        batch.drop_column("model_tokens")
        batch.drop_column("model_calls")
