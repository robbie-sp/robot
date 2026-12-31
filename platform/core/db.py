import logging
import sqlite3
from contextlib import closing, contextmanager
from contextvars import ContextVar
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
CORE_OWNER = "core"
_ACTIONS = {
    sqlite3.SQLITE_INSERT: "INSERT",
    sqlite3.SQLITE_UPDATE: "UPDATE",
    sqlite3.SQLITE_DELETE: "DELETE",
}

log = logging.getLogger(__name__)
_writer: ContextVar[str] = ContextVar("writer", default=CORE_OWNER)
_table_owners: dict[str, str] = {}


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
    dbapi_connection.set_authorizer(_authorize)  # type: ignore[attr-defined]


def owner_of(obj: object) -> str:
    """Return the top-level package of the module that defines `obj`."""
    return str(obj.__module__).split(".")[0]  # type: ignore[attr-defined]


def _load_table_owners() -> None:
    _table_owners.clear()
    for mapper in Base.registry.mappers:
        _table_owners[mapper.local_table.description] = owner_of(mapper.class_)


def _authorize(
    action: int, table: str | None, _arg2: str | None, _db: str | None, _src: str | None
) -> int:
    """Deny a write to a mapped table whose owner is not the current writer."""
    if action not in _ACTIONS or table is None or table.startswith("sqlite_"):
        return sqlite3.SQLITE_OK
    if table not in _table_owners:
        _load_table_owners()
    owner = _table_owners.get(table)
    writer = _writer.get()
    if owner is None or owner == writer:
        return sqlite3.SQLITE_OK
    log.error(
        "refused %s on %s (owned by %s) by code running as %s",
        _ACTIONS[action],
        table,
        owner,
        writer,
    )
    return sqlite3.SQLITE_DENY


@contextmanager
def writing_as(db: Session, owner: str) -> Generator[None]:
    """Let writes to `owner`'s tables, and no others, through while the body runs.

    Pending changes are flushed first as the caller, and the body's own are
    flushed before the writer is reset, since the ORM writes later than the line
    that changes a row.
    """
    db.flush()
    token = _writer.set(owner)
    try:
        yield
        db.flush()
    finally:
        _writer.reset(token)


def make_engine(db_path: Path) -> Engine:
    """Open a SQLite engine with foreign keys on, WAL journaling and a write guard.

    The guard is SQLite's authorizer: a write to an app's tables is refused unless
    made under `writing_as` that app. Statements are not cached, since SQLite
    runs the authorizer only when it prepares one.

    A writer waits up to `BUSY_TIMEOUT_S` for another's write lock, since some
    transactions hold it across a GitHub call (a merge, or a Session's PR check).
    """
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"timeout": BUSY_TIMEOUT_S, "cached_statements": 0},
    )
    event.listen(engine, "connect", _set_sqlite_pragmas)
    return engine


@contextmanager
def transaction(
    engine: Engine,
    waker: Waker | None = None,
    *,
    immediate: bool = False,
    snapshot: bool = False,
) -> Generator[Session]:
    """Commit on clean exit then wake `waker`; roll back and re-raise on error.

    pysqlite begins a transaction only at its first write, so each read before
    then sees whatever is committed at that moment. An `immediate` transaction
    takes the write lock before anything else, so all its reads see one state
    and other writers wait for it. A `snapshot` one reads one state too but
    takes no lock and holds no writer up; it is for reading only.
    """
    with Session(engine, expire_on_commit=False) as session:
        try:
            if immediate:
                session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            elif snapshot:
                session.connection().exec_driver_sql("BEGIN")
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
