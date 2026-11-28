import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

logger = logging.getLogger(__name__)

RESTART_EXIT_CODE = 75
EXIT_DELAY_S = 0.5
BUILD_DIR_PREFIX = ".dist-build-"
_update_running = threading.Lock()


def _build_ui(ui_dir: Path) -> None:
    """Build the UI into a temporary directory, then swap it in as `dist`.

    The UI's build script must accept Vite's `--outDir` and `--emptyOutDir`.
    A failed build leaves the served `dist` untouched.
    """
    built = Path(tempfile.mkdtemp(prefix=BUILD_DIR_PREFIX, dir=ui_dir))
    try:
        subprocess.run(
            ["npm", "run", "build", "--", "--outDir", built.name, "--emptyOutDir"],
            cwd=ui_dir,
            check=True,
        )
        dist = ui_dir / "dist"
        previous = ui_dir / f"{BUILD_DIR_PREFIX}previous"
        shutil.rmtree(previous, ignore_errors=True)
        if dist.exists():
            dist.rename(previous)
        built.rename(dist)
        shutil.rmtree(previous, ignore_errors=True)
    finally:
        shutil.rmtree(built, ignore_errors=True)


def update(checkout_dir: Path) -> None:
    """Pull Core's checkout, sync its dependencies and build the UI."""
    subprocess.run(["git", "pull", "--ff-only"], cwd=checkout_dir, check=True)
    subprocess.run(["uv", "sync", "--frozen"], cwd=checkout_dir, check=True)
    ui_dir = checkout_dir / "platform" / "ui"
    subprocess.run(["npm", "ci"], cwd=ui_dir, check=True)
    _build_ui(ui_dir)


def run_update(checkout_dir: Path, on_failure: Callable[[str], None]) -> None:
    """Update `checkout_dir`, then exit so systemd restarts Core.

    A failing step does not exit: `on_failure` gets the error and Core keeps
    running. Releases the single-flight lock when the update fails.
    """
    try:
        update(checkout_dir)
    except Exception as error:
        logger.exception("updating %s failed; Core keeps running", checkout_dir)
        try:
            on_failure(f"{type(error).__name__}: {error}")
        finally:
            _update_running.release()
        return
    time.sleep(EXIT_DELAY_S)
    os._exit(RESTART_EXIT_CODE)


def perform(
    checkout_dir: Path, on_failure: Callable[[str], None]
) -> threading.Thread | None:
    """Update `checkout_dir` in the background, then exit so systemd restarts Core.

    Call it only after the transaction that asked for the restart has
    committed. The update runs on its own thread so the request can answer
    while it works. Only one update runs at a time: a call while one runs does
    nothing and returns None.
    """
    if not _update_running.acquire(blocking=False):
        logger.info("a Core update is already running; ignoring the restart")
        return None
    thread = threading.Thread(
        target=run_update, args=(checkout_dir, on_failure), daemon=True
    )
    try:
        thread.start()
    except BaseException:
        _update_running.release()
        raise
    return thread
