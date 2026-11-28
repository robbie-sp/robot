import re
import tarfile
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from core.db import backup_database

if TYPE_CHECKING:
    from pathlib import Path

    from core.config import Config

TIMESTAMP_FORMAT = "%Y%m%d-%H%M%S"
BACKUP_NAME = re.compile(
    r"(?:core-(?P<db>\d{8}-\d{6})\.db|artifacts-(?P<tar>\d{8}-\d{6})\.tar\.gz)"
)


def backup(config: Config, now: datetime) -> list[Path]:
    """Back up `core.db` and `artifacts/` as of `now`, then prune old backups.

    `now` is local time without a zone; it names the new files
    (`core-<YYYYmmdd-HHMMSS>.db`, `artifacts-<same>.tar.gz`). Backups whose name
    is more than `backup_keep_days` before `now` are deleted. Returns the new paths.
    """
    destination = config.backup_dir or config.runtime_dir / "backups"
    destination.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime(TIMESTAMP_FORMAT)
    database = destination / f"core-{stamp}.db"
    archive = destination / f"artifacts-{stamp}.tar.gz"
    backup_database(config.runtime_dir / "core.db", database)
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(config.runtime_dir / "artifacts", arcname="artifacts")
    _prune(destination, now - timedelta(days=config.backup_keep_days))
    return [database, archive]


def _prune(directory: Path, cutoff: datetime) -> None:
    for path in directory.iterdir():
        named = BACKUP_NAME.fullmatch(path.name)
        if named:
            taken = datetime.strptime(  # noqa: DTZ007
                named["db"] or named["tar"], TIMESTAMP_FORMAT
            )
            if taken < cutoff:
                path.unlink()
