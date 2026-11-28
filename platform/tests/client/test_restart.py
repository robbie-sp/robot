import asyncio
import os
import threading
import time

import pytest
from checkout_support import commit, git, isolate_git, write_shim
from sqlalchemy import select
from work_support import append_fact

from core.client import restart
from core.client.requests import CoreRestartRequested
from core.history import FactContext, FactRow
from core.work import SessionInterrupted, SessionRow

OWNER = FactContext(principal="owner")
UV_SHIM = """
echo "uv $*" >> "$SHIM_LOG"
broken="$(cat BROKEN 2>/dev/null || true)"
case "$1" in
    sync) [ "$broken" != sync ] ;;
    run) [ "$broken" != preflight ] ;;
esac
"""
NPM_SHIM = """
echo "npm $*" >> "$SHIM_LOG"
if [ "$1" = run ]; then
    out=""
    while [ $# -gt 0 ]; do
        if [ "$1" = --outDir ]; then out="$2"; fi
        shift
    done
    echo new > "$out/index.html"
    [ "$(cat ../../BROKEN 2>/dev/null || true)" != build ]
fi
"""


@pytest.fixture(autouse=True)
def fresh_update_lock(monkeypatch):
    monkeypatch.setattr(restart, "_update_running", threading.Lock())


def test_perform_updates_then_exits_with_75(tmp_path, monkeypatch):
    exited = threading.Event()
    codes = []
    monkeypatch.setattr(restart, "update", lambda _: None)
    monkeypatch.setattr(restart, "EXIT_DELAY_S", 0)
    monkeypatch.setattr(
        restart.os, "_exit", lambda code: (codes.append(code), exited.set())
    )

    restart.perform(tmp_path, lambda _: pytest.fail("reported a failure"))

    assert exited.wait(5)
    assert codes == [75]


def test_failed_update_reports_and_does_not_exit(tmp_path, monkeypatch):
    codes = []
    errors = []

    def fail(_):
        msg = "pull failed"
        raise RuntimeError(msg)

    monkeypatch.setattr(restart, "update", fail)
    monkeypatch.setattr(restart.os, "_exit", codes.append)
    assert restart._update_running.acquire(blocking=False)

    restart.run_update(tmp_path, errors.append)

    assert codes == []
    assert errors == ["RuntimeError: pull failed"]
    assert not restart._update_running.locked()


def test_lock_is_released_when_the_thread_cannot_start(tmp_path, monkeypatch):
    def refuse(_):
        msg = "can't start new thread"
        raise RuntimeError(msg)

    monkeypatch.setattr(restart.threading.Thread, "start", refuse)

    with pytest.raises(RuntimeError, match="can't start"):
        restart.perform(tmp_path, lambda _: None)

    assert not restart._update_running.locked()


def test_a_second_restart_while_one_runs_is_a_no_op(tmp_path, monkeypatch):
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()
    updates = []

    def slow_update(checkout_dir):
        updates.append(checkout_dir)
        started.set()
        assert release.wait(5)
        msg = "stop here"
        raise RuntimeError(msg)

    monkeypatch.setattr(restart, "update", slow_update)
    monkeypatch.setattr(restart.os, "_exit", lambda _: pytest.fail("exited"))

    thread = restart.perform(tmp_path, lambda _: finished.set())
    assert started.wait(5)
    second = restart.perform(tmp_path, lambda _: pytest.fail("second restart ran"))
    release.set()
    assert finished.wait(5)
    assert thread is not None
    thread.join(5)

    assert second is None
    assert updates == [tmp_path]


def test_restart_can_run_again_after_a_failure(tmp_path, monkeypatch):
    failures = []
    updates = []

    def fail(checkout_dir):
        updates.append(checkout_dir)
        msg = "no"
        raise RuntimeError(msg)

    monkeypatch.setattr(restart, "update", fail)
    for _ in range(2):
        thread = restart.perform(tmp_path, failures.append)
        assert thread is not None
        thread.join(5)

    assert len(updates) == 2
    assert failures == ["RuntimeError: no"] * 2


def make_checkout(tmp_path, monkeypatch, new_files):
    """Core's checkout at an old commit serving the old UI; origin has a new commit.

    `uv` and `npm` are shims logging to `tmp_path/shims.log`. A `BROKEN` file in
    the checkout naming `sync`, `build` or `preflight` makes that step fail.
    Returns the checkout, its old commit and the new one.
    """
    isolate_git(monkeypatch, tmp_path)
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-q")
    old = commit(origin, {"platform/ui/package.json": "{}\n"}, "old")
    checkout = tmp_path / "checkout"
    git(tmp_path, "clone", "-q", str(origin), str(checkout))
    (checkout / "platform" / "ui" / "dist").mkdir()
    (checkout / "platform" / "ui" / "dist" / "index.html").write_text("old\n")
    new = commit(origin, new_files, "new")
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", UV_SHIM)
    write_shim(bin_dir, "npm", NPM_SHIM)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("SHIM_LOG", str(tmp_path / "shims.log"))
    return checkout, old, new


def restart_failures(core):
    with core.services.transaction() as db:
        return [
            row.payload["error"]
            for row in db.scalars(
                select(FactRow).where(FactRow.type == "CoreRestartFailed")
            )
        ]


def wait_for_restart_failure(core):
    deadline = time.monotonic() + 30
    while not (failures := restart_failures(core)):
        assert time.monotonic() < deadline, "no CoreRestartFailed recorded"
        time.sleep(0.05)
    return failures


@pytest.mark.parametrize("broken", ["pull", "sync", "build", "preflight"])
def test_preflight_failure_resets_checkout(core, tmp_path, monkeypatch, broken):
    files = {"core.py": "new\n"} if broken == "pull" else {"BROKEN": broken}
    checkout, old, _new = make_checkout(tmp_path, monkeypatch, files)
    if broken == "pull":
        git(checkout, "remote", "set-url", "origin", str(tmp_path / "missing"))
    monkeypatch.setattr(restart.os, "_exit", lambda _: pytest.fail("exited"))

    with core.services.transaction() as db:
        core.services.router.submit(db, CoreRestartRequested(), OWNER)
    (error,) = wait_for_restart_failure(core)

    assert git(checkout, "rev-parse", "HEAD") == old
    assert git(checkout, "status", "--porcelain", "--untracked-files=no") == ""
    ui = checkout / "platform" / "ui"
    assert (ui / "dist" / "index.html").read_text() == "old\n"
    assert sorted(p.name for p in ui.iterdir()) == ["dist", "package.json"]
    assert error.startswith("CalledProcessError: ")
    log = (tmp_path / "shims.log").read_text().splitlines()
    assert log[-1] == "uv sync --frozen"
    assert not core.services.restart.draining


def test_update_that_passes_preflight_exits_75(core, tmp_path, monkeypatch):
    checkout, _old, new = make_checkout(tmp_path, monkeypatch, {"core.py": "new\n"})
    exited = threading.Event()
    codes = []
    monkeypatch.setattr(restart, "EXIT_DELAY_S", 0)
    monkeypatch.setattr(
        restart.os, "_exit", lambda code: (codes.append(code), exited.set())
    )

    with core.services.transaction() as db:
        core.services.router.submit(db, CoreRestartRequested(), OWNER)

    assert exited.wait(30)
    assert codes == [75]
    assert restart_failures(core) == []
    assert git(checkout, "rev-parse", "HEAD") == new
    ui = checkout / "platform" / "ui"
    assert (ui / "dist" / "index.html").read_text() == "new\n"
    assert (ui / ".dist-previous" / "index.html").read_text() == "old\n"
    log = (tmp_path / "shims.log").read_text().splitlines()
    assert log[-1] == "uv run --frozen python -m core preflight"


def test_failed_reset_reports_both_errors(tmp_path, monkeypatch):
    calls = []

    def run(command, **_kwargs):
        calls.append(command)
        if command[:2] == ["git", "rev-parse"]:
            return restart.subprocess.CompletedProcess(command, 0, stdout="abc\n")
        if command[:2] == ["git", "reset"] or "preflight" in command:
            raise restart.subprocess.CalledProcessError(1, command)
        return restart.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(restart.subprocess, "run", run)

    with pytest.raises(RuntimeError) as raised:
        restart.update(tmp_path)

    assert "preflight" in str(raised.value)
    assert "resetting to abc also failed" in str(raised.value)
    assert ["git", "reset", "--hard", "abc"] in calls


async def test_when_idle_waits_for_sessions(core, dev_state, monkeypatch):
    updates = []
    monkeypatch.setattr(
        restart,
        "perform",
        lambda checkout_dir, _on_failure: updates.append(checkout_dir),
    )

    with core.services.transaction() as db:
        core.services.router.submit(db, CoreRestartRequested(mode="when_idle"), OWNER)
    assert core.services.restart.draining
    with core.services.transaction() as db:
        assert core.sessions.startable(db) == []

    runner = asyncio.create_task(core.sessions.run())
    try:
        await asyncio.sleep(0.3)
        assert updates == []

        with core.services.transaction() as db:
            session_id = db.scalars(
                select(SessionRow.id).where(SessionRow.step_id == dev_state["step_id"])
            ).one()
            append_fact(
                db,
                SessionInterrupted(session_id=session_id),
                dev_state["project_id"],
                dev_state["task_id"],
                dev_state["step_id"],
            )
        async with asyncio.timeout(5):
            while not updates:  # noqa: ASYNC110
                await asyncio.sleep(0.05)
    finally:
        runner.cancel()
        await asyncio.gather(runner, return_exceptions=True)

    assert updates[0] == core.services.config.checkout_dir


def test_failed_update_ends_draining_and_is_recorded(core, monkeypatch):
    failures = []
    monkeypatch.setattr(
        restart, "perform", lambda _dir, on_failure: failures.append(on_failure)
    )
    coordinator = core.services.restart

    coordinator.request("when_idle")
    assert failures == []
    coordinator.idle()
    failures[0]("RuntimeError: npm failed")

    assert not coordinator.draining
    assert restart_failures(core) == ["RuntimeError: npm failed"]


def test_restart_now_while_draining_starts_at_once(core, monkeypatch):
    updates = []
    monkeypatch.setattr(restart, "perform", lambda checkout_dir, _: updates.append(1))
    coordinator = core.services.restart

    coordinator.request("when_idle")
    coordinator.request("now")

    assert updates == [1]
