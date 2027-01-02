"""development: the Manager's "fork" becomes "situation" in Step inputs and Notes

History keeps the old key: its Facts are immutable, and State is not rebuilt from
them.

Revision ID: 0006_situation
Revises: 0005_red_main
Create Date: 2027-01-02
"""

import json
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0006_situation"
down_revision: str | None = "0005_red_main"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _renamed(data: dict[str, object], old: str, new: str) -> dict[str, object]:
    return {new if key == old else key: value for key, value in data.items()}


def _rename(old: str, new: str) -> None:
    bind = op.get_bind()
    for name, column in (("steps", "input"), ("notes", "provenance")):
        table = sa.table(
            name,
            sa.column("id", sa.Integer),
            sa.column("app", sa.String),
            sa.column(column, sa.JSON),
        )
        rows = bind.execute(
            sa.select(table.c.id, table.c[column]).where(table.c.app == "development")
        ).all()
        for row_id, data in rows:
            changed = _renamed(data, old, new)
            # A Note keeps the input to run a Manager Step again as JSON text.
            if "manage_input" in changed:
                held = json.loads(str(changed["manage_input"]))
                changed["manage_input"] = json.dumps(_renamed(held, old, new))
            if changed != data:
                bind.execute(
                    sa.update(table)
                    .where(table.c.id == row_id)
                    .values({column: changed})
                )


def upgrade() -> None:
    _rename("fork", "situation")


def downgrade() -> None:
    _rename("situation", "fork")
