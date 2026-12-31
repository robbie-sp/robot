import sqlite3

from alembic import command

from core.db import alembic_config


def test_the_migration_ranks_active_projects_oldest_first(tmp_path):
    no_apps = tmp_path / "no-apps"
    no_apps.mkdir()
    db_path = tmp_path / "core.db"
    config = alembic_config(f"sqlite:///{db_path}", no_apps)
    command.upgrade(config, "0004_note_templates")
    conn = sqlite3.connect(db_path)
    states = {30: "active", 10: "active", 15: "done", 20: "active", 25: "abandoned"}
    for project_id, state in states.items():
        conn.execute(
            "insert into projects (id, app, title, goal, state, last_activity_at, "
            "consecutive_failures) values (?, 'a', 't', 'g', ?, '2026-01-01', 0)",
            (project_id, state),
        )
    conn.commit()

    command.upgrade(config, "0005_project_rank")
    ranks = dict(conn.execute("select id, rank from projects").fetchall())
    assert ranks == {10: 1, 20: 2, 30: 3, 15: None, 25: None}

    command.downgrade(config, "0004_note_templates")
    columns = {row[1] for row in conn.execute("pragma table_info(projects)")}
    conn.close()
    assert "rank" not in columns
