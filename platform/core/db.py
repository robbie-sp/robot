import shutil
from contextlib import contextmanager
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
def transaction(engine: Engine, waker: Waker | None = None) -> Generator[Session]:
    """Commit on clean exit then wake `waker`; roll back and re-raise on error."""
    with Session(engine, expire_on_commit=False) as session:
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
    if waker is not None:
        waker.wake()


def migrate(db_path: Path) -> None:
    """Upgrade `db_path` to head, first copying a behind-head file to `.pre-<rev>`."""
    alembic_config = AlembicConfig(str(ALEMBIC_INI))
    alembic_config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    head = ScriptDirectory.from_config(alembic_config).get_current_head()
    if db_path.exists():
        engine = make_engine(db_path)
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
        engine.dispose()
        if current != head:
            shutil.copy2(
                db_path, db_path.with_name(f"{db_path.name}.pre-{current or 'base'}")
            )
    command.upgrade(alembic_config, "head")
