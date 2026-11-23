import threading

from core.client import restart


def test_update_pulls_syncs_and_builds_the_ui(tmp_path, monkeypatch):
    calls = []

    def record(command, *, cwd, check):
        assert check is True
        calls.append((command, cwd))

    monkeypatch.setattr(restart.subprocess, "run", record)

    restart.update(tmp_path)

    ui = tmp_path / "platform" / "ui"
    assert calls == [
        (["git", "pull", "--ff-only"], tmp_path),
        (["uv", "sync"], tmp_path),
        (["npm", "ci"], ui),
        (["npm", "run", "build"], ui),
    ]


def test_perform_updates_then_exits_with_75(tmp_path, monkeypatch):
    exited = threading.Event()
    codes = []
    monkeypatch.setattr(restart, "update", lambda _: None)
    monkeypatch.setattr(restart, "EXIT_DELAY_S", 0)
    monkeypatch.setattr(
        restart.os, "_exit", lambda code: (codes.append(code), exited.set())
    )

    restart.perform(tmp_path)

    assert exited.wait(5)
    assert codes == [75]


def test_failed_update_is_logged_and_does_not_exit(tmp_path, monkeypatch, caplog):
    codes = []

    def fail(_):
        msg = "pull failed"
        raise RuntimeError(msg)

    monkeypatch.setattr(restart, "update", fail)
    monkeypatch.setattr(restart.os, "_exit", codes.append)

    restart._update_then_exit(tmp_path)

    assert codes == []
    assert "updating" in caplog.text
