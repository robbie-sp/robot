import shutil
from pathlib import Path

import pytest
from sqlalchemy import text

import core.db as db_module
from core.db import make_engine, migrate, transaction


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


def test_engine_pragmas(tmp_path):
    eng = make_engine(tmp_path / "x.db")
    with eng.connect() as conn:
        assert conn.execute(text("pragma foreign_keys")).scalar_one() == 1
        assert conn.execute(text("pragma journal_mode")).scalar_one() == "wal"


def test_migrate_on_fresh_file_creates_db(tmp_path):
    migrate(tmp_path / "core.db")
    assert (tmp_path / "core.db").exists()


def test_engine_fixture_is_migrated(engine):
    with engine.connect() as conn:
        assert conn.execute(text("select 1")).scalar_one() == 1


def test_migrate_copies_db_behind_head_before_upgrading(tmp_path, monkeypatch):
    scripts = tmp_path / "scripts"
    shutil.copytree(
        Path(db_module.ALEMBIC_INI).parent / "migrations",
        scripts,
        ignore=shutil.ignore_patterns("versions", "__pycache__"),
    )
    (scripts / "versions").mkdir()
    ini = tmp_path / "alembic.ini"
    ini.write_text(f"[alembic]\nscript_location = {scripts}\n")
    monkeypatch.setattr(db_module, "ALEMBIC_INI", ini)

    db_path = tmp_path / "core.db"
    migrate(db_path)
    assert not list(tmp_path.glob("core.db.pre-*"))

    (scripts / "versions" / "r1_first.py").write_text(
        'revision = "r1"\ndown_revision = None\n'
        "from alembic import op\n"
        'def upgrade():\n    op.execute("create table t (a int)")\n'
        "def downgrade():\n    pass\n",
    )
    migrate(db_path)
    assert (tmp_path / "core.db.pre-base").exists()
    with make_engine(db_path).connect() as conn:
        assert conn.execute(text("select count(*) from t")).scalar_one() == 0

    (scripts / "versions" / "r2_second.py").write_text(
        'revision = "r2"\ndown_revision = "r1"\n'
        "from alembic import op\n"
        'def upgrade():\n    op.execute("create table u (a int)")\n'
        "def downgrade():\n    pass\n",
    )
    migrate(db_path)
    assert (tmp_path / "core.db.pre-r1").exists()


def test_engine_waits_a_minute_for_the_write_lock(tmp_path):
    eng = make_engine(tmp_path / "x.db")
    with eng.connect() as conn:
        assert conn.execute(text("PRAGMA busy_timeout")).scalar_one() == 60_000
    eng.dispose()
