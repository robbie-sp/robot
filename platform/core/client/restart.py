import contextlib
import logging
import os
import shutil
import signal
import subprocess
import threading
import time
from typing import TYPE_CHECKING, Literal

from core.config import REPO_ROOT

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

logger = logging.getLogger(__name__)

RESTART_EXIT_CODE = 75
EXIT_DELAY_S = 0.5
TERMINATE_GRACE_S = 5
UPDATE_SCRIPT = REPO_ROOT / "deploy" / "update.sh"
PREFLIGHT_COMMAND = ["uv", "run", "--frozen", "python", "-m", "core", "preflight"]
# `deploy/update.sh` keeps the UI it replaced here, for a reset or rollback.
PREVIOUS_UI = "platform/ui/.dist-previous"
_update_running = threading.Lock()


def git_head(checkout_dir: Path) -> str:
    """Return the commit `checkout_dir` has checked out."""
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=checkout_dir,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _run_bounded(command: list[str], cwd: Path, timeout_s: float) -> None:
    """Run `command` in `cwd` in its own process group; fail past `timeout_s`.

    A timeout SIGTERMs the group, waits `TERMINATE_GRACE_S`, then SIGKILLs it,
    so nothing it started keeps running, and re-raises the `TimeoutExpired`.
    A non-zero exit raises `CalledProcessError`.
    """
    with subprocess.Popen(command, cwd=cwd, start_new_session=True) as process:
        try:
            returncode = process.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(timeout=TERMINATE_GRACE_S)
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            raise
    if returncode != 0:
        raise subprocess.CalledProcessError(returncode, command)


def _restore_previous_ui(checkout_dir: Path) -> None:
    """Serve the UI the last update replaced again, if it kept one."""
    previous = checkout_dir / PREVIOUS_UI
    if not previous.is_dir():
        return
    dist = previous.with_name("dist")
    if dist.exists():
        shutil.rmtree(dist)
    previous.rename(dist)


def _reset(checkout_dir: Path, head: str) -> None:
    """Put `checkout_dir` back at `head`, with its dependencies and its UI."""
    subprocess.run(["git", "reset", "--hard", head], cwd=checkout_dir, check=True)
    _restore_previous_ui(checkout_dir)
    subprocess.run(["uv", "sync", "--frozen"], cwd=checkout_dir, check=True)


def update(checkout_dir: Path, timeout_s: float) -> None:
    """Update `checkout_dir` with `deploy/update.sh`, then pre-flight the new code.

    Each of the two may run for `timeout_s`. On any failure, a timeout
    included, the checkout goes back to the commit it was at, with that
    commit's dependencies and UI, and the error is re-raised. If going back
    fails too, the RuntimeError raised names both failures.
    """
    head = git_head(checkout_dir)
    try:
        _run_bounded([str(UPDATE_SCRIPT), str(checkout_dir)], checkout_dir, timeout_s)
        _run_bounded(PREFLIGHT_COMMAND, checkout_dir, timeout_s)
    except Exception as error:
        try:
            _reset(checkout_dir, head)
        except Exception as reset_error:
            msg = (
                f"{type(error).__name__}: {error}; resetting to {head} also failed: "
                f"{type(reset_error).__name__}: {reset_error}"
            )
            raise RuntimeError(msg) from reset_error
        raise


def run_update(
    checkout_dir: Path, timeout_s: float, on_failure: Callable[[str], None]
) -> None:
    """Update `checkout_dir`, then exit so systemd restarts Core.

    A failing step does not exit: `on_failure` gets the error and Core keeps
    running. Releases the single-flight lock when the update fails.
    """
    try:
        update(checkout_dir, timeout_s)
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
    checkout_dir: Path, timeout_s: float, on_failure: Callable[[str], None]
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
        target=run_update, args=(checkout_dir, timeout_s, on_failure), daemon=True
    )
    try:
        thread.start()
    except BaseException:
        _update_running.release()
        raise
    return thread


class RestartCoordinator:
    """Starts Core's update now, or once no Session runs.

    While `draining`, the Session runner starts no Step, and calls `idle` when
    no Session runs. A failed update ends draining, then reports the error to
    `on_failure`. The update and its pre-flight may each run for `timeout_s`.
    """

    def __init__(
        self, checkout_dir: Path, timeout_s: float, on_failure: Callable[[str], None]
    ) -> None:
        self._checkout_dir = checkout_dir
        self.timeout_s = timeout_s
        self._on_failure = on_failure
        self.draining = False

    def request(self, mode: Literal["now", "when_idle"]) -> None:
        """Start the update now, or drain Sessions and start it when idle."""
        if mode == "now":
            perform(self._checkout_dir, self.timeout_s, self._failed)
        else:
            self.draining = True

    def idle(self) -> None:
        """No Session runs while draining: start the update unless it runs."""
        if not _update_running.locked():
            perform(self._checkout_dir, self.timeout_s, self._failed)

    def _failed(self, error: str) -> None:
        self.draining = False
        self._on_failure(error)
