import pytest
from manager_support import REPO, Dev

from core.config import Config
from core.policy import Policy
from core.route import Router
from core.wiring import build_services
from core.work import register


class NoGitHub:
    def pr_close(self, repo, number):
        pytest.fail("no PR is closed in these tests")


@pytest.fixture
def router():
    router = Router(Policy())
    register(router, NoGitHub())
    return router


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
