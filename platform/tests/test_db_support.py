import sqlite3
from contextlib import closing

from alembic import command
from db_support import migrate_or_copy

from core.config import DEFAULT_APPS_DIR
from core.db import alembic_config, migrate


def contents(db_path):
    """The schema and the applied revisions of the database at `db_path`."""
    with closing(sqlite3.connect(db_path)) as db:
        schema = db.execute(
            "select type, name, sql from sqlite_master order by type, name"
        ).fetchall()
        heads = db.execute("select version_num from alembic_version order by 1")
        return schema, heads.fetchall()


def test_a_new_database_is_as_migrate_makes_it(tmp_path, migrated_db):
    migrate(tmp_path / "migrated.db", DEFAULT_APPS_DIR)

    migrate_or_copy(migrated_db, tmp_path / "copied.db", DEFAULT_APPS_DIR)

    assert contents(tmp_path / "copied.db") == contents(tmp_path / "migrated.db")


def test_an_existing_database_is_upgraded_not_replaced(tmp_path, migrated_db):
    db_path = tmp_path / "core.db"
    config = alembic_config(f"sqlite:///{db_path}", DEFAULT_APPS_DIR)
    command.upgrade(config, "0004_note_templates")

    migrate_or_copy(migrated_db, db_path, DEFAULT_APPS_DIR)

    assert contents(db_path)[1] == contents(migrated_db)[1]
    assert (tmp_path / "core.db.pre-0004_note_templates").exists()


def test_another_apps_directory_is_migrated_without_the_copy(tmp_path, migrated_db):
    no_apps = tmp_path / "no-apps"
    no_apps.mkdir()
    migrate(tmp_path / "migrated.db", no_apps)

    migrate_or_copy(migrated_db, tmp_path / "core.db", no_apps)

    assert contents(tmp_path / "core.db") == contents(tmp_path / "migrated.db")
