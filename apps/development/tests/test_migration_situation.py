import json
import sqlite3
from pathlib import Path

from alembic import command

from core.db import alembic_config

APPS_DIR = Path(__file__).resolve().parents[2]


def _step(conn, step_id, app, data):
    conn.execute(
        "insert into steps (id, app, kind, state, input) values (?, ?, 'k', 'done', ?)",
        (step_id, app, json.dumps(data)),
    )


def _note(conn, note_id, app, provenance):
    conn.execute(
        "insert into notes (id, app, priority, raised_by, title, body_md, provenance, "
        "responses, state) values (?, ?, 'high', 'm', 't', 'b', ?, '[]', 'open')",
        (note_id, app, json.dumps(provenance)),
    )


def _stored(conn, query):
    return {row_id: json.loads(value) for row_id, value in conn.execute(query)}


STEPS = "select id, input from steps"
NOTES = "select id, provenance from notes"


def test_the_migration_renames_the_stored_key_to_situation(tmp_path):
    db_path = tmp_path / "core.db"
    config = alembic_config(f"sqlite:///{db_path}", APPS_DIR)
    command.upgrade(config, "0005_red_main")
    conn = sqlite3.connect(db_path)
    _step(conn, 1, "development", {"fork": "rounds", "scope_task_id": 4})
    _step(conn, 2, "development", {"fork": None})
    _step(conn, 3, "development", {"owner_asked": True})
    _step(conn, 4, "other", {"fork": "kept"})
    _note(conn, 1, "development", {"fork": "beneath", "task_id": "2"})
    held = json.dumps({"fork": "flag", "scope_task_id": None})
    _note(conn, 2, "development", {"fork": "flag", "manage_input": held})
    _note(conn, 3, "other", {"fork": "kept"})
    conn.commit()

    command.upgrade(config, "0006_situation")

    assert _stored(conn, STEPS) == {
        1: {"situation": "rounds", "scope_task_id": 4},
        2: {"situation": None},
        3: {"owner_asked": True},
        4: {"fork": "kept"},
    }
    notes = _stored(conn, NOTES)
    assert notes[1] == {"situation": "beneath", "task_id": "2"}
    assert notes[2]["situation"] == "flag"
    assert json.loads(notes[2]["manage_input"]) == {
        "situation": "flag",
        "scope_task_id": None,
    }
    assert notes[3] == {"fork": "kept"}

    command.downgrade(config, "0005_red_main")

    assert _stored(conn, STEPS)[1] == {"fork": "rounds", "scope_task_id": 4}
    assert _stored(conn, NOTES)[1] == {"fork": "beneath", "task_id": "2"}
    conn.close()
