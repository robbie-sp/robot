import sqlite3
from contextlib import closing

import pytest
from alembic import command
from sqlalchemy import inspect, text

from core.config import DEFAULT_APPS_DIR
from core.db import alembic_config, make_engine, migrate, transaction


def test_transaction_commits_and_wakes(tmp_path):
    woke = []

    class W:
        def wake(self):
            woke.append(1)

    eng = make_engine(tmp_path / "x.db")
    with transaction(eng, W()) as db:
        db.execute(text("create table t (a int)"))
    assert woke == [1]
    with eng.connect() as conn:
        assert conn.execute(text("select count(*) from t")).scalar_one() == 0


def insert_then_fail(eng, waker):
    msg = "boom"
    with transaction(eng, waker) as db:
        db.execute(text("insert into t values (1)"))
        raise RuntimeError(msg)


def test_transaction_rolls_back(tmp_path):
    woke = []

    class W:
        def wake(self):
            woke.append(1)

    eng = make_engine(tmp_path / "x.db")
    with transaction(eng) as db:
        db.execute(text("create table t (a int)"))
    with pytest.raises(RuntimeError):
        insert_then_fail(eng, W())
    assert woke == []
    with eng.connect() as conn:
        assert conn.execute(text("select count(*) from t")).scalar_one() == 0


def test_immediate_transaction_reads_one_state_while_other_writers_wait(tmp_path):
    eng = make_engine(tmp_path / "x.db")
    with transaction(eng) as db:
        db.execute(text("create table t (a int)"))
    with transaction(eng, immediate=True) as db:
        before = db.execute(text("select count(*) from t")).scalar_one()
        with (
            closing(sqlite3.connect(tmp_path / "x.db", timeout=0)) as other,
            pytest.raises(sqlite3.OperationalError, match="locked"),
        ):
            other.execute("insert into t values (1)")
        after = db.execute(text("select count(*) from t")).scalar_one()
    assert before == after == 0


def test_engine_pragmas(tmp_path):
    eng = make_engine(tmp_path / "x.db")
    with eng.connect() as conn:
        assert conn.execute(text("pragma foreign_keys")).scalar_one() == 1
        assert conn.execute(text("pragma journal_mode")).scalar_one() == "wal"


def test_migrate_on_fresh_file_creates_db(tmp_path):
    migrate(tmp_path / "core.db", DEFAULT_APPS_DIR)
    assert (tmp_path / "core.db").exists()


def test_engine_fixture_is_migrated(engine):
    with engine.connect() as conn:
        assert conn.execute(text("select 1")).scalar_one() == 1


def test_migrate_upgrades_core_and_app_heads(tmp_path):
    db_path = tmp_path / "core.db"
    migrate(db_path, DEFAULT_APPS_DIR)
    engine = make_engine(db_path)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert {"projects", "tasks", "dev_projects", "dev_tasks"} <= tables


def test_migrate_copies_with_sqlite_backup_before_upgrading(tmp_path):
    no_apps = tmp_path / "no-apps"
    no_apps.mkdir()
    db_path = tmp_path / "core.db"
    migrate(db_path, no_apps)
    assert not list(tmp_path.glob("core.db.pre-*"))

    # An open connection keeps its committed row in the WAL, not the main file:
    # only an online backup copies it.
    keep = sqlite3.connect(db_path)
    keep.execute(
        "insert into apps (name, lifecycle, manifest_hash) values ('x', 'live', 'h')"
    )
    keep.commit()
    migrate(db_path, DEFAULT_APPS_DIR)
    keep.close()

    (copy,) = tmp_path.glob("core.db.pre-*")
    assert copy.name == "core.db.pre-0003_sources_trust"
    backup = sqlite3.connect(copy)
    assert backup.execute("select name from apps").fetchall() == [("x",)]
    tables = {name for (name,) in backup.execute("select name from sqlite_master")}
    backup.close()
    assert "dev_tasks" not in tables


def test_engine_waits_a_minute_for_the_write_lock(tmp_path):
    eng = make_engine(tmp_path / "x.db")
    with eng.connect() as conn:
        assert conn.execute(text("PRAGMA busy_timeout")).scalar_one() == 60_000
    eng.dispose()


def test_items_migration_keeps_rows_and_scopes_ids_to_the_channel(tmp_path):
    no_apps = tmp_path / "no-apps"
    no_apps.mkdir()
    db_path = tmp_path / "core.db"
    command.upgrade(alembic_config(f"sqlite:///{db_path}", no_apps), "0002_triggers")
    conn = sqlite3.connect(db_path)
    insert = (
        "insert into items (id, channel, external_id, originator, verified, "
        "trust_level, kind, body, url, handled) "
        "values (?, ?, 'x1', 'a', 1, 'unknown', 'comment', 'b', 'u', 0)"
    )
    conn.execute(insert, (1, "github"))
    conn.commit()
    conn.close()

    migrate(db_path, no_apps)

    conn = sqlite3.connect(db_path)
    assert conn.execute("select id, channel, external_id from items").fetchall() == [
        (1, "github", "x1")
    ]
    conn.execute(insert, (2, "mail"))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(insert, (3, "mail"))
    conn.close()
