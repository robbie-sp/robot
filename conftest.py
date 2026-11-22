from typing import TYPE_CHECKING

import pytest

from core.db import make_engine, migrate

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

    from sqlalchemy import Engine


@pytest.fixture
def engine(tmp_path: Path) -> Generator[Engine]:
    db_path = tmp_path / "core.db"
    migrate(db_path)
    engine = make_engine(db_path)
    yield engine
    engine.dispose()
