import pytest

from core.policy import Policy
from core.route import Router
from core.work import register


class NoGitHub:
    def pr_close(self, repo, number):
        pytest.fail("no PR is closed in these tests")


@pytest.fixture
def router():
    router = Router(Policy())
    register(router, NoGitHub())
    return router
