from sqlalchemy import select

from core.client import restart
from core.client.requests import CoreRestartRequested
from core.config import Config
from core.history import FactContext
from core.registry import AppRow
from core.sources import OriginatorRow
from core.tools.github import GhCli
from core.wiring import build_services

REPO = "robbie-sp/robot"


def make_services(tmp_path, fake_github):
    runtime = tmp_path / "runtime"
    config = Config(runtime_dir=runtime, repos=[REPO])
    return build_services(config, github=fake_github.tool(runtime))


def test_build_services_creates_runtime_directories(tmp_path, fake_github):
    s = make_services(tmp_path, fake_github)
    runtime = tmp_path / "runtime"
    for sub in ("artifacts/sessions", "repos", "worktrees"):
        assert (runtime / sub).is_dir()
    assert (runtime / "core.db").exists()
    s.engine.dispose()


def test_every_request_type_has_handler(tmp_path, fake_github):
    s = make_services(tmp_path, fake_github)
    s.router.assert_complete()
    s.engine.dispose()


def test_build_services_installs_manifests_and_seeds_owner(tmp_path, fake_github):
    s = make_services(tmp_path, fake_github)
    with s.transaction() as db:
        assert db.get_one(AppRow, "development").lifecycle == "live"
        (owner,) = db.scalars(select(OriginatorRow)).all()
        assert owner.originator == "robbie-sp"
        assert owner.trust_level == "internal"
    s.engine.dispose()


def test_build_services_twice_is_idempotent(tmp_path, fake_github):
    make_services(tmp_path, fake_github).engine.dispose()
    s = make_services(tmp_path, fake_github)
    with s.transaction() as db:
        assert len(db.scalars(select(AppRow)).all()) == 1
    s.engine.dispose()


def test_default_github_is_gh_cli(tmp_path):
    s = build_services(Config(runtime_dir=tmp_path / "runtime"))
    assert isinstance(s.github, GhCli)
    s.engine.dispose()


def test_core_restart_handler_performs_restart(tmp_path, fake_github, monkeypatch):
    calls = []
    monkeypatch.setattr(restart, "perform", calls.append)
    s = make_services(tmp_path, fake_github)
    with s.transaction() as db:
        s.router.submit(db, CoreRestartRequested(), FactContext(principal="owner"))
    assert calls == [s.config.checkout_dir]
    s.engine.dispose()
