import subprocess
import threading

import pytest

from core.client import restart


@pytest.fixture(autouse=True)
def fresh_update_lock(monkeypatch):
    monkeypatch.setattr(restart, "_update_running", threading.Lock())


def make_ui(tmp_path):
    ui = tmp_path / "platform" / "ui"
    (ui / "dist").mkdir(parents=True)
    (ui / "dist" / "index.html").write_text("old")
    return ui


def build_into_out_dir(command, cwd, *, fail):
    out_dir = cwd / command[command.index("--outDir") + 1]
    assert out_dir.is_dir()
    (out_dir / "index.html").write_text("new")
    if fail:
        raise subprocess.CalledProcessError(1, command)


def test_update_pulls_syncs_and_builds_the_ui_into_a_temp_dir(tmp_path, monkeypatch):
    calls = []
    ui = make_ui(tmp_path)

    def run(command, *, cwd, check):
        assert check is True
        calls.append((command, cwd))
        if command[:3] == ["npm", "run", "build"]:
            build_into_out_dir(command, cwd, fail=False)

    monkeypatch.setattr(restart.subprocess, "run", run)

    restart.update(tmp_path)

    *before_build, (build, build_cwd) = calls
    assert before_build == [
        (["git", "pull", "--ff-only"], tmp_path),
        (["uv", "sync", "--frozen"], tmp_path),
        (["npm", "ci"], ui),
    ]
    assert build[:4] == ["npm", "run", "build", "--"]
    assert build[4] == "--outDir"
    assert build[-1] == "--emptyOutDir"
    assert build[5] != "dist"
    assert build_cwd == ui
    assert (ui / "dist" / "index.html").read_text() == "new"
    assert [p.name for p in ui.iterdir()] == ["dist"]


def test_failed_build_keeps_the_served_dist(tmp_path, monkeypatch):
    ui = make_ui(tmp_path)

    def run(command, *, cwd, check):
        if command[:3] == ["npm", "run", "build"]:
            build_into_out_dir(command, cwd, fail=True)

    monkeypatch.setattr(restart.subprocess, "run", run)

    with pytest.raises(subprocess.CalledProcessError):
        restart.update(tmp_path)

    assert (ui / "dist" / "index.html").read_text() == "old"
    assert [p.name for p in ui.iterdir()] == ["dist"]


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
