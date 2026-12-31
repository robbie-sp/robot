import sqlite3

from alembic import command

from core.db import alembic_config


def test_the_migration_leaves_every_project_unpaused(tmp_path):
    no_apps = tmp_path / "no-apps"
    no_apps.mkdir()
    db_path = tmp_path / "core.db"
    config = alembic_config(f"sqlite:///{db_path}", no_apps)
    command.upgrade(config, "0005_project_rank")
    conn = sqlite3.connect(db_path)
    conn.execute(
        "insert into projects (id, app, title, goal, state, last_activity_at, "
        "consecutive_failures) values (1, 'a', 't', 'g', 'active', '2026-01-01', 0)"
    )
    conn.commit()

    command.upgrade(config, "0006_project_paused")
    assert conn.execute("select paused from projects").fetchall() == [(0,)]

    command.downgrade(config, "0005_project_rank")
    columns = {row[1] for row in conn.execute("pragma table_info(projects)")}
    conn.close()
    assert "paused" not in columns
