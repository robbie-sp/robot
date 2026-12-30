import sqlite3

from alembic import command

from core.db import alembic_config


def _notes_at_0003(tmp_path):
    no_apps = tmp_path / "no-apps"
    no_apps.mkdir()
    db_path = tmp_path / "core.db"
    config = alembic_config(f"sqlite:///{db_path}", no_apps)
    command.upgrade(config, "0003_sources_trust")
    conn = sqlite3.connect(db_path)
    for note_id, kind in enumerate(["steer", "authorise", "do", "info"], start=1):
        conn.execute(
            "insert into notes (id, app, kind, priority, raised_by, title, body_md, "
            "provenance, responses, state) "
            "values (?, 'a', ?, 'normal', 'm', 't', 'b', '{}', '[]', 'open')",
            (note_id, kind),
        )
    conn.commit()
    conn.close()
    return config, db_path


def _kinds(db_path):
    conn = sqlite3.connect(db_path)
    try:
        return [k for (k,) in conn.execute("select kind from notes order by id")]
    finally:
        conn.close()


def test_the_migration_maps_old_kinds_and_back(tmp_path):
    config, db_path = _notes_at_0003(tmp_path)

    command.upgrade(config, "0004_note_templates")
    assert _kinds(db_path) == ["question", "decide", "info", "info"]
    conn = sqlite3.connect(db_path)
    columns = {row[1] for row in conn.execute("pragma table_info(notes)")}
    conn.close()
    assert {"why", "exact_action", "envelope"} <= columns

    command.downgrade(config, "0003_sources_trust")
    assert _kinds(db_path) == ["steer", "decide", "info", "info"]
    conn = sqlite3.connect(db_path)
    columns = {row[1] for row in conn.execute("pragma table_info(notes)")}
    conn.close()
    assert not {"why", "exact_action", "envelope"} & columns
