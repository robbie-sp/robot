import argparse
import asyncio
import logging
import tempfile
from datetime import datetime
from pathlib import Path

from alembic import command

from core.backup import backup
from core.config import DEFAULT_APPS_DIR, load_config
from core.db import alembic_config
from core.preflight import preflight
from core.wiring import build_core, run_core


def serve() -> None:
    """Load the configuration, build Core and run it."""
    core = build_core(load_config())
    asyncio.run(run_core(core))


def migrations_check() -> None:
    """Upgrade a temporary database to every head, then check models match it.

    Covers Core's revisions and those of every app in the repo's `apps/`.
    Raises if a model differs from what the revisions build.
    """
    with tempfile.TemporaryDirectory() as directory:
        config = alembic_config(
            f"sqlite:///{Path(directory) / 'core.db'}", DEFAULT_APPS_DIR
        )
        command.upgrade(config, "heads")
        command.check(config)


def backup_command() -> None:
    """Back up `core.db` and `artifacts/` now; see `core.backup.backup`."""
    for path in backup(load_config(), datetime.now()):  # noqa: DTZ005
        logging.getLogger(__name__).info("wrote %s", path)


def preflight_command() -> None:
    """Check this code can start Core; see `core.preflight.preflight`.

    A failure raises out of `main`, so the process exits 1 with the error.
    """
    preflight(load_config())


COMMANDS = {
    "serve": serve,
    "migrations-check": migrations_check,
    "backup": backup_command,
    "preflight": preflight_command,
}
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def main(argv: list[str] | None = None) -> None:
    """Run the command named in `argv` (default: the process's arguments).

    Logs at INFO, each line with its time, level and logger name.
    """
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    parser = argparse.ArgumentParser(prog="python -m core")
    parser.add_argument("command", nargs="?", choices=COMMANDS, default="serve")
    COMMANDS[parser.parse_args(argv).command]()


if __name__ == "__main__":
    main()
