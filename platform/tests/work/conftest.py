import pytest

from core.policy import Policy
from core.route import Router
from core.work import register


@pytest.fixture
def router():
    router = Router(Policy())
    register(router)
    return router
