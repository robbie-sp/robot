import pytest
from fakes.memory_github import MemoryGitHub
from manager_support import REPO, Dev
from work_support import installed_apps

from core.config import Config
from core.policy import Policy
from core.route import Router
from core.wiring import build_services
from core.work import register


@pytest.fixture
def router():
    router = Router(Policy())
    register(router, installed_apps())
    return router


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "real_git: use the fake `gh` script and bare repos, not the in-process fake",
    )


@pytest.fixture
def dev(request, tmp_path):
    """A Dev over an in-process GitHub; `real_git` selects real git and `gh`."""
    if request.node.get_closest_marker("real_git"):
        fake_github = request.getfixturevalue("fake_github")
    else:
        fake_github = MemoryGitHub()
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    runtime = tmp_path / "runtime"
    config = Config(
        runtime_dir=runtime, apps={"development": {"repos": [REPO]}}, core_repo=REPO
    )
    services = build_services(config, github=fake_github.tool(runtime))
    yield Dev(services, fake_github, tmp_path)
    services.engine.dispose()
