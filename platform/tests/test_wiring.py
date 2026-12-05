import json
from pathlib import Path

import httpx
import pytest
import uvicorn
from sqlalchemy import select

from core.client import restart
from core.client.requests import CoreRestartRequested
from core.config import Config
from core.gateway import GatewayNotConfiguredError
from core.history import FactContext, FactRow
from core.policy import OriginatorRow
from core.registry import AppRow
from core.tools.github import GhCli
from core.wiring import _once_serving, build_core, build_services, record_rollback

REPO = "robbie-sp/robot"
FIXTURE_APPS = Path(__file__).resolve().parent / "fixture_apps"


def make_services(tmp_path, fake_github):
    runtime = tmp_path / "runtime"
    config = Config(runtime_dir=runtime, apps={"development": {"repos": [REPO]}})
    return build_services(config, github=fake_github.tool(runtime))


def test_build_services_creates_runtime_directories(tmp_path, fake_github):
    s = make_services(tmp_path, fake_github)
    runtime = tmp_path / "runtime"
    for sub in ("artifacts/sessions", "worktrees"):
        assert (runtime / sub).is_dir()
    assert (runtime / "core.db").exists()
    s.engine.dispose()


def test_every_request_type_has_handler(core):
    """build_core registers the last handlers (the subscriber skip) after services."""
    core.services.router.assert_complete()


def test_build_services_installs_manifests_and_seeds_owner(tmp_path, fake_github):
    s = make_services(tmp_path, fake_github)
    with s.transaction() as db:
        assert db.get_one(AppRow, "development").lifecycle == "live"
        assert db.get_one(AppRow, "noticeboard").lifecycle == "live"
        (owner,) = db.scalars(select(OriginatorRow)).all()
        assert owner.originator == "robbie-sp"
        assert owner.trust_level == "internal"
    s.engine.dispose()


def test_build_services_twice_is_idempotent(tmp_path, fake_github):
    make_services(tmp_path, fake_github).engine.dispose()
    s = make_services(tmp_path, fake_github)
    with s.transaction() as db:
        assert set(db.scalars(select(AppRow.name))) == {"development", "noticeboard"}
    s.engine.dispose()


def test_default_github_is_gh_cli(tmp_path):
    s = build_services(Config(runtime_dir=tmp_path / "runtime"))
    assert isinstance(s.github, GhCli)
    s.engine.dispose()


def count_facts(services, fact_type):
    with services.transaction() as db:
        return len(db.scalars(select(FactRow).where(FactRow.type == fact_type)).all())


def test_core_restart_handler_performs_restart_after_commit(
    tmp_path, fake_github, monkeypatch
):
    calls = []
    s = make_services(tmp_path, fake_github)

    def perform(checkout_dir, _timeout_s, on_failure):
        calls.append((checkout_dir, count_facts(s, "CoreRestartRequested"), on_failure))

    monkeypatch.setattr(restart, "perform", perform)
    with s.transaction() as db:
        s.router.submit(db, CoreRestartRequested(), FactContext(principal="owner"))
    ((checkout_dir, committed_facts, _),) = calls
    assert checkout_dir == s.config.checkout_dir
    assert committed_facts == 1
    s.engine.dispose()


def submit_restart_then_fail(services):
    with services.transaction() as db:
        services.router.submit(
            db, CoreRestartRequested(), FactContext(principal="owner")
        )
        msg = "later error"
        raise RuntimeError(msg)


def test_core_restart_is_not_performed_when_the_transaction_rolls_back(
    tmp_path, fake_github, monkeypatch
):
    monkeypatch.setattr(restart, "perform", lambda *_: pytest.fail("restarted"))
    s = make_services(tmp_path, fake_github)
    with pytest.raises(RuntimeError, match="later error"):
        submit_restart_then_fail(s)
    assert count_facts(s, "CoreRestartRequested") == 0
    s.engine.dispose()


def test_restart_failure_is_recorded_as_a_fact_in_its_own_transaction(
    tmp_path, fake_github, monkeypatch
):
    calls = []
    monkeypatch.setattr(
        restart,
        "perform",
        lambda _dir, _timeout_s, on_failure: calls.append(on_failure),
    )
    s = make_services(tmp_path, fake_github)
    with s.transaction() as db:
        s.router.submit(db, CoreRestartRequested(), FactContext(principal="owner"))
    generation = s.bus.generation

    calls[0]("RuntimeError: npm failed")

    with s.transaction() as db:
        failed = db.scalars(
            select(FactRow).where(FactRow.type == "CoreRestartFailed")
        ).one()
    assert failed.principal == "core:client"
    assert failed.payload == {"error": "RuntimeError: npm failed"}
    assert s.bus.generation > generation
    s.engine.dispose()


async def test_core_runs_with_only_the_echo_app(tmp_path, fake_github):
    runtime = tmp_path / "runtime"
    config = Config(runtime_dir=runtime, apps_dir=FIXTURE_APPS)
    core = build_core(config, github=fake_github.tool(runtime))
    assert core.services.front_door == "echo"
    assert list(core.services.apps) == ["echo"]
    transport = httpx.ASGITransport(app=core.app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8765"
    ) as client:
        response = await client.get("/api/health")
    assert response.status_code == 200
    core.services.engine.dispose()


def restart_failures(services):
    with services.transaction() as db:
        return [
            row.payload["error"]
            for row in db.scalars(
                select(FactRow).where(FactRow.type == "CoreRestartFailed")
            )
        ]


ROLLED_BACK_ERROR = (
    "rolled back from bad1 to good2 at 2026-11-28T09:00:00Z: "
    "the new code failed to start"
)


def test_record_rollback_appends_core_restart_failed_and_removes_the_file(
    tmp_path, fake_github
):
    s = make_services(tmp_path, fake_github)
    rolled_back = s.config.runtime_dir / "rolled-back.json"
    rolled_back.write_text(
        json.dumps({"from": "bad1", "to": "good2", "at": "2026-11-28T09:00:00Z"})
    )
    generation = s.bus.generation

    record_rollback(s)

    assert restart_failures(s) == [ROLLED_BACK_ERROR]
    assert not rolled_back.exists()
    assert s.bus.generation > generation
    record_rollback(s)
    assert len(restart_failures(s)) == 1
    s.engine.dispose()


async def test_once_serving_records_the_rollback_even_when_last_good_fails(
    core, caplog
):
    """`checkout_dir` is no git checkout, so writing `last-good.json` fails."""
    runtime = core.services.config.runtime_dir
    (runtime / "rolled-back.json").write_text(
        json.dumps({"from": "bad1", "to": "good2", "at": "2026-11-28T09:00:00Z"})
    )

    server = uvicorn.Server(uvicorn.Config(core.app))
    server.started = True

    await _once_serving(core, server)

    assert restart_failures(core.services) == [ROLLED_BACK_ERROR]
    assert not (runtime / "last-good.json").exists()
    assert "recording last-good.json failed" in caplog.text


def gateway_config(tmp_path, credential_file, **extra):
    return Config(
        runtime_dir=tmp_path / "runtime",
        apps={"development": {"repos": [REPO]}},
        gateway_enabled=True,
        gateway_credential_file=credential_file,
        **extra,
    )


def test_the_gateway_is_off_by_default(core):
    assert core.gateway is None


def test_the_gateway_is_built_from_a_good_credential_file(tmp_path, fake_github):
    key = tmp_path / "key"
    key.write_text("sk-x")
    key.chmod(0o600)
    config = gateway_config(tmp_path, key)
    built = build_core(config, github=fake_github.tool(config.runtime_dir))
    assert built.gateway is not None
    built.services.engine.dispose()


@pytest.mark.parametrize("mode", [0o640, 0o644, 0o604])
def test_a_group_or_world_readable_credential_file_refuses_to_start(
    tmp_path, fake_github, mode
):
    key = tmp_path / "key"
    key.write_text("sk-x")
    key.chmod(mode)
    config = gateway_config(tmp_path, key)
    with pytest.raises(GatewayNotConfiguredError, match="0600"):
        build_core(config, github=fake_github.tool(config.runtime_dir))


def test_a_missing_or_unset_credential_file_refuses_to_start(tmp_path, fake_github):
    for key in (tmp_path / "absent", None):
        config = gateway_config(tmp_path, key)
        with pytest.raises(GatewayNotConfiguredError, match="gateway_credential_file"):
            build_core(config, github=fake_github.tool(config.runtime_dir))
