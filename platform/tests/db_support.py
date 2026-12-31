"""A test's database, copied from one migrated once: migrating costs far more."""

from typing import TYPE_CHECKING

from core.config import DEFAULT_APPS_DIR
from core.db import backup_database, migrate

if TYPE_CHECKING:
    from pathlib import Path


def migrate_or_copy(migrated: Path, db_path: Path, apps_dir: Path) -> None:
    """Do what `migrate(db_path, apps_dir)` does, copying `migrated` where it can.

    `migrated` is a database at every head of `DEFAULT_APPS_DIR`. An existing
    file, or another apps directory, is really migrated.
    """
    if apps_dir == DEFAULT_APPS_DIR and not db_path.exists():
        backup_database(migrated, db_path)
    else:
        migrate(db_path, apps_dir)
