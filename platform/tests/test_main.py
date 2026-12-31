import asyncio
import json
import logging
import subprocess
import sys

import pytest
import uvicorn
from alembic.runtime.migration import MigrationContext
from checkout_support import commit, git, isolate_git
from sqlalchemy import select

import core.__main__ as entry
from core.config import Config
from core.history import FactContext, SubscriberRunner
from core.inbox import NoteRaiseRequested, NoteResponse
from core.wiring import build_core, run_core
from core.work import SessionRow

MANAGER = FactContext(principal="manager:development", app="development")


class Serve:
    """Replaces uvicorn.Server; `serve` runs the test's behaviour then returns.

    The server reports `started` (bound and serving) only if the test says so.
    """

    def __init__(self, monkeypatch):
        self.configs = []
        self._monkeypatch = monkeypatch

    def __call__(self, behaviour, *, started=False):
        configs = self.configs

        class FakeServer:
            def __init__(self, config):
                configs.append(config)
                self.started = started

            async def serve(self):
                await behaviour()

        self._monkeypatch.setattr(uvicorn, "Server", FakeServer)


@pytest.fixture
def serve(monkeypatch):
    return Serve(monkeypatch)


class Recorder:
    name = "recorder"

    def __init__(self):
        self.seen = []

    def handle(self, db, fact):
        self.seen.append(fact.type)


class FailsOnNote:
    name = "fails"

    def handle(self, db, fact):
        if fact.type == "NoteRaiseRequested":
            msg = "boom"
            raise RuntimeError(msg)


def raise_note(core):
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind="info",
                title="t",
                body_md="b",
                responses=[NoteResponse(id="ack", label="Ack")],
            ),
            MANAGER,
        )


def test_build_core_wires_manager(core):
    assert [s.name for s in core.subscribers.subscribers] == [
        "manager:development",
        "manager:noticeboard",
        "core:sequencer",
        "core:scheduler",
    ]


async def test_run_core_recovers_sessions_before_serving(core, dev_state, serve):
    states = []

    async def behaviour():
        with core.services.transaction() as db:
            states.extend(db.scalars(select(SessionRow.state)))

    serve(behaviour)

    await run_core(core)

    assert states == ["interrupted"]
    (config,) = serve.configs
    assert (config.host, config.port) == ("127.0.0.1", 8765)


async def test_run_core_catches_up_subscribers_before_serving(core, serve):
    raise_note(core)
    recorder = Recorder()
    core.subscribers = SubscriberRunner(
        core.services.engine, core.services.bus, [recorder]
    )
    seen_at_serve = []

    async def behaviour():
        seen_at_serve.extend(recorder.seen)

    serve(behaviour)

    await run_core(core)

    assert seen_at_serve[:2] == ["NoteRaiseRequested", "RequestAllowed"]


async def test_run_core_keeps_serving_when_a_subscriber_stops(core, serve):
    core.subscribers = SubscriberRunner(
        core.services.engine, core.services.bus, [FailsOnNote()]
    )

    async def behaviour():
        await asyncio.to_thread(raise_note, core)
        async with asyncio.timeout(5):
            while not core.subscribers.stopped:  # noqa: ASYNC110
                await asyncio.sleep(0.01)
        await asyncio.sleep(0.2)

    serve(behaviour)

    await asyncio.wait_for(run_core(core), 10)

    assert core.subscribers.stopped["fails"].error == "boom"


async def test_run_core_serves_when_catch_up_fails(core, serve):
    raise_note(core)
    core.subscribers = SubscriberRunner(
        core.services.engine, core.services.bus, [FailsOnNote()]
    )
    stopped_at_serve = []

    async def behaviour():
        stopped_at_serve.extend(
            (name, stopped.error) for name, stopped in core.subscribers.stopped.items()
        )

    serve(behaviour)

    await asyncio.wait_for(run_core(core), 10)

    assert stopped_at_serve == [("fails", "boom")]


async def test_run_core_fails_when_a_loop_raises(core, serve, monkeypatch):
    async def boom():
        msg = "sessions died"
        raise RuntimeError(msg)

    async def behaviour():
        await asyncio.sleep(30)

    monkeypatch.setattr(core.sessions, "run", boom)
    serve(behaviour)

    with pytest.raises(ExceptionGroup) as raised:
        await asyncio.wait_for(run_core(core), 10)

    assert raised.group_contains(RuntimeError, match="sessions died")


async def test_run_core_fails_when_the_scheduler_loop_raises(core, serve, monkeypatch):
    async def boom():
        msg = "scheduler died"
        raise RuntimeError(msg)

    async def behaviour():
        await asyncio.sleep(30)

    monkeypatch.setattr(core.triggers, "run", boom)
    serve(behaviour)

    with pytest.raises(ExceptionGroup) as raised:
        await asyncio.wait_for(run_core(core), 10)

    assert raised.group_contains(RuntimeError, match="scheduler died")


async def test_run_core_records_last_good_once_serving(
    core, serve, tmp_path, monkeypatch
):
    isolate_git(monkeypatch, tmp_path)
    checkout = core.services.config.checkout_dir
    checkout.mkdir()
    git(checkout, "init", "-q")
    head = commit(checkout, {"README": "core\n"}, "core")
    previous_ui = checkout / "platform" / "ui" / ".dist-previous"
    previous_ui.mkdir(parents=True)
    last_good = core.services.config.runtime_dir / "last-good.json"

    async def behaviour():
        async with asyncio.timeout(5):
            # The previous UI is removed after the file is written.
            while not last_good.exists() or previous_ui.exists():  # noqa: ASYNC110
                await asyncio.sleep(0.01)

    serve(behaviour, started=True)

    await asyncio.wait_for(run_core(core), 10)

    recorded = json.loads(last_good.read_text())
    assert recorded["commit"] == head
    with core.services.engine.connect() as connection:
        heads = MigrationContext.configure(connection).get_current_heads()
    assert heads
    assert recorded["heads"] == sorted(heads)
    assert not previous_ui.exists()


async def test_run_core_records_nothing_until_serving(core, serve):
    serve(lambda: asyncio.sleep(0.2))

    await asyncio.wait_for(run_core(core), 10)

    assert not (core.services.config.runtime_dir / "last-good.json").exists()


@pytest.mark.parametrize("argv", [[], ["serve"]])
def test_main_loads_config_builds_and_runs_core(monkeypatch, tmp_path, argv):
    config = Config(runtime_dir=tmp_path)
    calls = []

    async def fake_run_core(core):
        calls.append(("run", core))

    monkeypatch.setattr(entry, "load_config", lambda: config)
    monkeypatch.setattr(entry, "build_core", lambda c: ("core", c))
    monkeypatch.setattr(entry, "run_core", fake_run_core)

    entry.main(argv)

    assert calls == [("run", ("core", config))]


def test_logging_configured(monkeypatch, tmp_path):
    configured = []

    async def fake_run_core(_core):
        pass

    monkeypatch.setattr(
        entry.logging, "basicConfig", lambda **kwargs: configured.append(kwargs)
    )
    monkeypatch.setattr(entry, "load_config", lambda: Config(runtime_dir=tmp_path))
    monkeypatch.setattr(entry, "build_core", lambda c: c)
    monkeypatch.setattr(entry, "run_core", fake_run_core)

    entry.main(["serve"])

    assert configured == [
        {
            "level": logging.INFO,
            "format": "%(asctime)s %(levelname)s %(name)s: %(message)s",
        }
    ]


def test_build_core_default_github(tmp_path):
    core = build_core(Config(runtime_dir=tmp_path / "runtime"))
    core.services.engine.dispose()


def test_migrations_check_passes():
    result = subprocess.run(
        [sys.executable, "-m", "core", "migrations-check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_backup_command_backs_up_with_loaded_config(monkeypatch, tmp_path):
    config = Config(runtime_dir=tmp_path)
    calls = []
    monkeypatch.setattr(entry, "load_config", lambda: config)
    monkeypatch.setattr(
        entry, "backup", lambda c, now: calls.append((c, now)) or [tmp_path / "b"]
    )

    entry.main(["backup"])

    ((used, now),) = calls
    assert used is config
    assert now.tzinfo is None
