import sys

import pytest
from session_support import FAKE_PI, EchoApp, RunnerEnv

from core.config import Config
from core.wiring import build_services
from core.work.sessions.runner import SessionRunner

REPO = "robbie-sp/robot"


@pytest.fixture
def runner_env(tmp_path, fake_github, monkeypatch):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    runtime = tmp_path / "runtime"
    config = Config(
        runtime_dir=runtime,
        apps={"development": {"repos": [REPO]}},
        pi_command=[sys.executable, str(FAKE_PI)],
    )
    services = build_services(config, github=fake_github.tool(runtime))
    app = EchoApp()
    runner = SessionRunner(services, {"development": app})
    yield RunnerEnv(services, runner, app, tmp_path, monkeypatch)
    services.engine.dispose()
