import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from session_support import FAKE_PI, fake_session_env
from sqlalchemy import select
from work_support import add_tasks, append_fact, create_project, start_step

from core.broker import BrokerSession, load_session
from core.config import Config
from core.history import FactRow, payload_of
from core.policy import AutonomyRow
from core.route import RequestRow
from core.wiring import build_services
from core.work import SessionStarted, StepActivated, TaskRow

if TYPE_CHECKING:
    from core.services import Services

REPO = "robbie-sp/robot"


@dataclass
class BrokerEnv:
    services: Services
    session: BrokerSession
    other: BrokerSession

    def facts(self, *types):
        with self.services.transaction() as db:
            rows = db.scalars(
                select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
            )
            return [payload_of(row) for row in rows]

    def rows(self, *types):
        with self.services.transaction() as db:
            return list(
                db.scalars(
                    select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
                )
            )

    def session_rows(self, *types):
        """The Facts of these types a Session made, not the setup's."""
        return [
            row for row in self.rows(*types) if row.principal.startswith("session:")
        ]

    def set_level(self, gate, level):
        with self.services.transaction() as db:
            db.get_one(AutonomyRow, ("development", gate)).level = level


def _begin(db, step_id, project_id, task_id):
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
                session_env=fake_session_env(tmp_path),
                **config,
            ),
            github=fake_github.tool(runtime),
        )
        made.append(services)
        return services

    yield make
    for services in made:
        services.engine.dispose()


def build_env(services) -> BrokerEnv:
    router = services.router
    with services.transaction() as db:
        project_id = create_project(db, router)
        add_tasks(db, router, project_id, "One")
        held = db.scalars(select(RequestRow.id).where(RequestRow.state == "held")).one()
        router.approve(db, held)
        task_id = db.scalars(
            select(TaskRow.id).where(
                TaskRow.project_id == project_id, TaskRow.closing.is_(False)
            )
        ).one()
        step_id = start_step(db, router, project_id, task_id=task_id, kind="execute")
        session_id = _begin(db, step_id, project_id, task_id)
        other_step = start_step(db, router, project_id)
        other_id = _begin(db, other_step, project_id, None)
        return BrokerEnv(
            services, load_session(db, session_id), load_session(db, other_id)
        )


@pytest.fixture
def env(make_services):
    return build_env(make_services())
