import pytest

from core.policy import Policy
from core.route import Router
from core.work import register


class FakeGitHub:
    def __init__(self):
        self.closed = []

    def pr_close(self, repo, number):
        self.closed.append((repo, number))


@pytest.fixture
def github():
    return FakeGitHub()


@pytest.fixture
def router(github):
    router = Router(Policy())
    register(router, github)
    return router
