import logging
import os
import subprocess
import threading
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

logger = logging.getLogger(__name__)

RESTART_EXIT_CODE = 75
EXIT_DELAY_S = 0.5


def update(checkout_dir: Path) -> None:
    """Pull Core's checkout, sync its dependencies and build the UI."""
    subprocess.run(["git", "pull", "--ff-only"], cwd=checkout_dir, check=True)
    subprocess.run(["uv", "sync"], cwd=checkout_dir, check=True)
    ui_dir = checkout_dir / "platform" / "ui"
    subprocess.run(["npm", "ci"], cwd=ui_dir, check=True)
    subprocess.run(["npm", "run", "build"], cwd=ui_dir, check=True)


def _update_then_exit(checkout_dir: Path) -> None:
    try:
        update(checkout_dir)
    except Exception:
        logger.exception("updating %s failed; Core keeps running", checkout_dir)
        return
    time.sleep(EXIT_DELAY_S)
    os._exit(RESTART_EXIT_CODE)


def perform(checkout_dir: Path) -> None:
    """Update `checkout_dir` in the background, then exit so systemd restarts Core.

    The update runs on its own thread so the transaction that asked for the
    restart commits, and the request answers, while it works; the exit comes
    after a short delay. A failing step is logged and Core keeps running.
    """
    threading.Thread(
        target=_update_then_exit, args=(checkout_dir,), daemon=True
    ).start()
