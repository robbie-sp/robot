import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

import httpx
import pytest
from gateway_support import FakeProvider
from session_support import FAKE_PI
from sqlalchemy import select
from work_support import add_tasks, append_fact, create_project, start_step

from core.config import Config
from core.gateway import Gateway
from core.route import RequestRow
from core.wiring import build_services
from core.work import SessionStarted, StepActivated, TaskRow

if TYPE_CHECKING:
    from core.services import Services

REPO = "robbie-sp/robot"


@dataclass
class GatewayEnv:
    services: Services
    gateway: Gateway
    provider: FakeProvider
    session_id: int

    def client(self):
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.gateway.app()),
            base_url="http://gateway",
        )


def begin_session(services):
    router = services.router
    with services.transaction() as db:
        project_id = create_project(db, router)
        add_tasks(db, router, project_id, "One")
        held = db.scalars(select(RequestRow.id).where(RequestRow.state == "held")).one()
        router.approve(db, held)
        task_id = db.scalars(
            select(TaskRow.id).where(
                TaskRow.project_id == project_id, TaskRow.task_type == "build"
            )
        ).one()
        step_id = start_step(db, router, project_id, task_id=task_id, kind="execute")
        row = append_fact(
            db,
            SessionStarted(step_id=step_id, run_id=uuid4().hex),
            project_id,
            task_id,
            step_id,
        )
        append_fact(db, StepActivated(step_id=step_id), project_id, task_id, step_id)
        return row.id


@pytest.fixture
def make_services(tmp_path, fake_github):
    made = []

    def make(**config):
        runtime = tmp_path / "runtime"
        fake_github.create_repo(REPO, {"README.md": "hello\n"})
        services = build_services(
            Config(
                runtime_dir=runtime,
                apps={"development": {"repos": [REPO]}},
                pi_command=[sys.executable, str(FAKE_PI)],
                **config,
            ),
            github=fake_github.tool(runtime),
        )
        made.append(services)
        return services

    yield make
    for services in made:
        services.engine.dispose()


@pytest.fixture
def credential(tmp_path):
    path = tmp_path / "key"
    path.write_text("sk-real-secret\n")
    path.chmod(0o600)
    return path


@pytest.fixture
def env(make_services, credential):
    services = make_services(gateway_enabled=True, gateway_credential_file=credential)
    provider = FakeProvider()
    gateway = Gateway(
        services,
        provider_url="http://provider",
        transport=httpx.ASGITransport(app=provider.app(), raise_app_exceptions=False),
    )
    return GatewayEnv(services, gateway, provider, begin_session(services))
