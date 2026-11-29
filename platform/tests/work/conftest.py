import pytest
from work_support import installed_apps

from core.policy import Policy
from core.route import Router
from core.work import register


@pytest.fixture
def router():
    router = Router(Policy())
    register(router, installed_apps())
    return router
