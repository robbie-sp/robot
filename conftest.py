from typing import TYPE_CHECKING

import pytest
from fakes.github_state import FakeGitHub

from core.config import DEFAULT_APPS_DIR
from core.db import make_engine, migrate
from core.policy import Policy
from core.route import Router

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

    from sqlalchemy import Engine


@pytest.fixture
def engine(tmp_path: Path) -> Generator[Engine]:
    db_path = tmp_path / "core.db"
    migrate(db_path, DEFAULT_APPS_DIR)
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
