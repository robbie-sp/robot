from functools import partial
from typing import TYPE_CHECKING

import pytest
from db_support import migrate_or_copy
from fakes.github_state import FakeGitHub

from core.config import DEFAULT_APPS_DIR
from core.db import backup_database, make_engine, migrate
from core.policy import Policy
from core.route import Router

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

    from sqlalchemy import Engine


@pytest.fixture(scope="session")
def migrated_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A database with every migration applied, to copy."""
    db_path = tmp_path_factory.mktemp("migrated") / "core.db"
    migrate(db_path, DEFAULT_APPS_DIR)
    return db_path


@pytest.fixture(autouse=True)
def copied_core_db(migrated_db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give a Core built in a test its new database as a copy of `migrated_db`."""
    monkeypatch.setattr("core.wiring.migrate", partial(migrate_or_copy, migrated_db))


@pytest.fixture
def engine(tmp_path: Path, migrated_db: Path) -> Generator[Engine]:
    db_path = tmp_path / "core.db"
    backup_database(migrated_db, db_path)
    engine = make_engine(db_path)
    yield engine
    engine.dispose()


@pytest.fixture
def router() -> Router:
    return Router(Policy())


@pytest.fixture
def fake_github(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub(tmp_path / "github")
    for name, value in fake.env().items():
        monkeypatch.setenv(name, value)
    return fake
