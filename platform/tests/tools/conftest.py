import pytest
from work_support import installed_apps

from core import work
from core.policy import Policy
from core.route import Router
from core.tools import github

REPO = "robbie-sp/robot"


@pytest.fixture
def tool(tmp_path, fake_github):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    return fake_github.tool(tmp_path / "runtime")


@pytest.fixture
def router(tool):
    router = Router(Policy())
    work.register(router, installed_apps())
    github.register(router, tool, "squash", REPO)
    return router
