import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from core.db import backup_database
from core.wiring import build_core

if TYPE_CHECKING:
    from core.config import Config


def preflight(config: Config) -> None:
    """Check that this code can start Core on `config`'s data, without serving.

    Loads the apps, copies `core.db` (if there is one) into a temporary runtime
    dir with an online backup, migrates the copy and builds Core against it.
    Nothing in `config.runtime_dir` is written. Raises on any failure.
    """
    with tempfile.TemporaryDirectory(prefix="robot-preflight-") as directory:
        runtime = Path(directory)
        database = config.runtime_dir / "core.db"
        if database.exists():
            backup_database(database, runtime / "core.db")
        core = build_core(config.model_copy(update={"runtime_dir": runtime}))
        core.services.engine.dispose()
