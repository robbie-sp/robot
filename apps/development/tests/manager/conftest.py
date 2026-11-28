import pytest
from manager_support import REPO, Dev

from core.config import Config
from core.wiring import build_services


@pytest.fixture
def dev(tmp_path, fake_github):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    runtime = tmp_path / "runtime"
    config = Config(
        runtime_dir=runtime, apps={"development": {"repos": [REPO]}}, core_repo=REPO
    )
    services = build_services(config, github=fake_github.tool(runtime))
    yield Dev(services, fake_github, tmp_path)
    services.engine.dispose()
