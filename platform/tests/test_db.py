import sqlite3
from contextlib import closing
from typing import cast

import pytest
from alembic import command
from sqlalchemy import ForeignKey, Table, inspect, select, text, update
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Mapped, mapped_column

from core.config import DEFAULT_APPS_DIR
from core.db import (
    Base,
    alembic_config,
    make_engine,
    migrate,
    owner_of,
    transaction,
    writing_as,
)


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
    assert copy.name == "core.db.pre-0004_note_templates"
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


class GuardA(Base):
    __tablename__ = "guard_a"
    __module__ = "pkg_a.models"
    id: Mapped[int] = mapped_column(primary_key=True)
    n: Mapped[int]


class GuardB(Base):
    __tablename__ = "guard_b"
    __module__ = "pkg_b.models"
    id: Mapped[int] = mapped_column(primary_key=True)
    a_id: Mapped[int] = mapped_column(ForeignKey("guard_a.id"))
    n: Mapped[int]


@pytest.fixture
def guarded(tmp_path):
    eng = make_engine(tmp_path / "g.db")
    Base.metadata.create_all(
        eng, tables=[cast("Table", m.__table__) for m in (GuardA, GuardB)]
    )
    with transaction(eng) as db, writing_as(db, "pkg_a"):
        db.add(GuardA(id=1, n=0))
    with transaction(eng) as db, writing_as(db, "pkg_b"):
        db.add(GuardB(id=1, a_id=1, n=0))
    return eng


def test_owner_of_is_the_top_level_package():
    assert owner_of(GuardB) == "pkg_b"


def refused(eng, body, owner="core"):
    """Run `body(db)` as `owner` in a transaction and expect the guard to refuse."""
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(eng) as db,
        writing_as(db, owner),
    ):
        body(db)


def test_core_cannot_insert_update_or_delete_another_owners_rows(guarded):
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(guarded) as db,
    ):
        db.add(GuardB(id=2, a_id=1, n=0))
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(guarded) as db,
    ):
        db.get_one(GuardB, 1).n = 5
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(guarded) as db,
    ):
        db.delete(db.get_one(GuardB, 1))
    with transaction(guarded) as db:
        assert db.get_one(GuardB, 1).n == 0


def test_the_owner_writes_its_own_rows(guarded):
    with transaction(guarded) as db:
        with writing_as(db, "pkg_b"):
            db.get_one(GuardB, 1).n = 5
            db.add(GuardB(id=2, a_id=1, n=0))
        with writing_as(db, "pkg_b"):
            db.delete(db.get_one(GuardB, 2))
    with transaction(guarded) as db:
        assert db.get_one(GuardB, 1).n == 5


def test_the_owner_cannot_write_another_owners_rows(guarded):
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(guarded) as db,
        writing_as(db, "pkg_b"),
    ):
        db.get_one(GuardA, 1).n = 5


def test_bulk_and_raw_writes_are_refused(guarded):
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(guarded) as db,
    ):
        db.execute(update(GuardB).values(n=9))
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(guarded) as db,
    ):
        db.execute(text("DELETE FROM guard_b"))


def test_a_statement_prepared_as_the_owner_is_not_reused_for_core(guarded):
    for owner in ("pkg_b", "core"):
        with transaction(guarded) as db:
            if owner == "core":
                with pytest.raises(DatabaseError, match="not authorized"):
                    db.execute(text("UPDATE guard_b SET n = 1"))
            else:
                with writing_as(db, owner):
                    db.execute(text("UPDATE guard_b SET n = 1"))


def test_reads_and_joins_work_for_any_writer(guarded):
    with transaction(guarded) as db:
        rows = db.execute(
            select(GuardA.n, GuardB.n).join(GuardB, GuardB.a_id == GuardA.id)
        ).all()
    assert rows == [(0, 0)]


def test_writing_as_resets_the_writer_when_its_body_raises(guarded):
    with transaction(guarded) as db:
        with pytest.raises(RuntimeError), writing_as(db, "pkg_b"):
            raise RuntimeError
        with pytest.raises(DatabaseError, match="not authorized"):
            db.execute(text("UPDATE guard_b SET n = 1"))


def test_writing_as_flushes_pending_changes_as_the_caller(guarded):
    def pending_then_switch(db):
        db.add(GuardB(id=2, a_id=1, n=0))
        with writing_as(db, "pkg_b"):
            pass

    refused(guarded, pending_then_switch)


def test_a_refusal_is_logged_once_with_table_action_and_writer(guarded, caplog):
    with pytest.raises(DatabaseError), transaction(guarded) as db:
        db.execute(text("UPDATE guard_b SET n = 1"))
    (record,) = [r for r in caplog.records if r.levelname == "ERROR"]
    message = record.getMessage()
    assert "UPDATE" in message
    assert "guard_b" in message
    assert "core" in message


def test_a_permitted_write_logs_nothing(guarded, caplog):
    with transaction(guarded) as db, writing_as(db, "pkg_b"):
        db.execute(text("UPDATE guard_b SET n = 1"))
    assert not caplog.records
