import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

if TYPE_CHECKING:
    from collections.abc import Generator

    from sqlalchemy.engine.interfaces import DBAPIConnection
    from sqlalchemy.pool import ConnectionPoolEntry

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
CORE_VERSIONS = ALEMBIC_INI.parent / "migrations" / "versions"
BUSY_TIMEOUT_S = 60


class Base(DeclarativeBase):
    """Declarative base for every State table."""


class Waker(Protocol):
    """Something to nudge after a commit, e.g. a subscriber runner."""

    def wake(self) -> None:
        """Wake the waiting party."""
        ...


def _set_sqlite_pragmas(
    dbapi_connection: DBAPIConnection,
    _connection_record: ConnectionPoolEntry,
) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def make_engine(db_path: Path) -> Engine:
    """Open a SQLite engine with foreign keys on and WAL journaling.

    A writer waits up to `BUSY_TIMEOUT_S` for another's write lock, since some
    transactions hold it across a GitHub call (a merge, or a Session's PR check).
    """
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"timeout": BUSY_TIMEOUT_S}
    )
    event.listen(engine, "connect", _set_sqlite_pragmas)
    return engine


@contextmanager
def transaction(
    engine: Engine, waker: Waker | None = None, *, immediate: bool = False
) -> Generator[Session]:
    """Commit on clean exit then wake `waker`; roll back and re-raise on error.

    pysqlite begins a transaction only at its first write, so each read before
    then sees whatever is committed at that moment. An `immediate` transaction
    takes the write lock before anything else, so all its reads see one state
    and other writers wait for it.
    """
    with Session(engine, expire_on_commit=False) as session:
        try:
            if immediate:
                session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
    if waker is not None:
        waker.wake()


def alembic_config(db_url: str, apps_dir: Path) -> AlembicConfig:
    """Return the Alembic config for Core's revisions and every app's in `apps_dir`.

    An app's revisions live in `<apps_dir>/<app>/migrations/versions`; `env.py`
    imports each app's runtime from `apps_dir` so app tables are in the metadata.
    """
    config = AlembicConfig(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", db_url)
    config.set_main_option("apps_dir", str(apps_dir))
    locations = [
        CORE_VERSIONS,
        *sorted(p for p in apps_dir.glob("*/migrations/versions") if p.is_dir()),
    ]
    config.set_main_option("path_separator", "newline")
    config.set_main_option(
        "version_locations", "\n".join(str(location) for location in locations)
    )
    return config


def backup_database(source: Path, destination: Path) -> None:
    """Copy the SQLite database `source` to `destination` with an online backup."""
    with (
        closing(sqlite3.connect(source)) as src,
        closing(sqlite3.connect(destination)) as dst,
    ):
        src.backup(dst)


def migrate(db_path: Path, apps_dir: Path) -> None:
    """Upgrade `db_path` to every head, Core's and each app's in `apps_dir`.

    A file behind the heads is first backed up to `.pre-<its heads>`, its
    recorded revisions sorted and joined by `+` (`base` if it has none).
    """
    config = alembic_config(f"sqlite:///{db_path}", apps_dir)
    script = ScriptDirectory.from_config(config)
    if db_path.exists():
        engine = make_engine(db_path)
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_heads()
        engine.dispose()
        # The file records only heads no other recorded head depends on, so
        # its applied revisions are those and everything they build on.
        applied = {r.revision for r in script.iterate_revisions(current, "base")}
        if not set(script.get_heads()) <= applied:
            suffix = "+".join(sorted(current)) or "base"
            backup_database(db_path, db_path.with_name(f"{db_path.name}.pre-{suffix}"))
    command.upgrade(config, "heads")
