"""The stacking record: `TaskStacked` and the two columns it projects."""

import sqlite3

from alembic import command

from core.config import DEFAULT_APPS_DIR
from core.db import alembic_config, migrate
from core.history import FactContext, append
from development.models import DevTaskRow, TaskStacked


def _stack(dev, task_id, base_task_id, base_sha):
    manager = FactContext(principal="manager:development", app="development")
    with dev.tx() as db:
        append(
            db,
            TaskStacked(task_id=task_id, base_task_id=base_task_id, base_sha=base_sha),
            manager,
        )


def test_task_stacked_sets_the_link_and_a_later_one_clears_it(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)

    _stack(dev, two.id, one.id, "a1")
    row = dev.get(DevTaskRow, two.id)
    assert (row.base_task_id, row.base_sha) == (one.id, "a1")

    _stack(dev, two.id, None, "b2")
    row = dev.get(DevTaskRow, two.id)
    assert (row.base_task_id, row.base_sha) == (None, "b2")


def test_a_task_starts_unstacked(dev):
    project_id = dev.project_with_tasks("One")
    row = dev.get(DevTaskRow, dev.build_tasks(project_id)[0].id)
    assert (row.base_task_id, row.base_sha) == (None, None)


def test_the_migration_leaves_existing_rows_unstacked(tmp_path):
    db_path = tmp_path / "core.db"
    url = f"sqlite:///{db_path}"
    command.upgrade(alembic_config(url, DEFAULT_APPS_DIR), "0003_documents")
    conn = sqlite3.connect(db_path)
    conn.execute(
        "insert into dev_tasks (task_id, branch, validate_failures) values (7, 'b', 0)"
    )
    conn.commit()
    conn.close()

    migrate(db_path, DEFAULT_APPS_DIR)

    conn = sqlite3.connect(db_path)
    assert conn.execute("select base_task_id, base_sha from dev_tasks").fetchall() == [
        (None, None)
    ]
    conn.close()
