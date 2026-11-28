import pytest

from core.client.restart import RestartCoordinator
from core.config import Config
from core.history import Bus
from core.policy import Policy
from core.route import Router
from core.services import Services
from core.sources import SweepHealth


@pytest.fixture
def services(tmp_path, engine, fake_github):
    """Services with no apps installed: the sweep's readers come from each test."""
    runtime = tmp_path / "runtime"
    return Services(
        config=Config(runtime_dir=runtime),
        engine=engine,
        bus=Bus(),
        router=Router(Policy()),
        github=fake_github.tool(runtime),
        apps={},
        front_door="development",
        sweep_health=SweepHealth(),
        restart=RestartCoordinator(tmp_path / "checkout", 60, lambda _error: None),
    )
