import asyncio
import json
import socket

import httpx
import pytest
import uvicorn
from gateway_support import FakeProvider
from session_support import EchoApp, RunnerEnv, facts_of
from sqlalchemy import select
from work_support import add_tasks, create_project, start_step

from core.gateway import Gateway, ModelUsed
from core.route import RequestRow
from core.work import SessionRow, StepFailed, StepRow, TaskRow
from core.work.sessions import runner as runner_module
from core.work.sessions.runner import SessionRunner


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def setup_step(services):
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
        return start_step(db, router, project_id, task_id=task_id, kind="execute")


async def serve(app, port):
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    task = asyncio.create_task(server.serve())
    while not server.started:  # noqa: ASYNC110 (uvicorn has no event for it)
        await asyncio.sleep(0.01)
    return server, task


@pytest.fixture
async def live(make_services, credential, tmp_path, monkeypatch):
    """A runner with a real gateway on one port and a fake provider on another."""
    provider = FakeProvider()
    provider_port, gateway_port = free_port(), free_port()
    provider_server, provider_task = await serve(provider.app(), provider_port)
    services = make_services(
        gateway_enabled=True,
        gateway_credential_file=credential,
        gateway_port=gateway_port,
    )
    gateway = Gateway(services, provider_url=f"http://127.0.0.1:{provider_port}")
    gateway_task = asyncio.create_task(gateway.run())
    await asyncio.sleep(0.3)
    runner = SessionRunner(services, {"development": EchoApp()}, None, gateway)
    yield (
        RunnerEnv(services, runner, EchoApp(), tmp_path, monkeypatch),
        gateway,
        provider,
    )
    gateway_task.cancel()
    provider_server.should_exit = True
    await provider_task


async def test_the_session_calls_the_model_through_the_gateway(live, tmp_path):
    env, gateway, provider = live
    step_id = setup_step(env.services)
    record = tmp_path / "call.json"
    env.scenario({"execute": [{"gateway_call_file": str(record)}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    call = json.loads(record.read_text())
    assert call["status"] == 200
    token = call["env"]["ROBOT_MODEL_TOKEN"]
    assert call["env"]["ANTHROPIC_API_KEY"] == token
    assert "sk-real-secret" not in json.dumps(call)
    assert call["files"] == ["models.json"]
    assert "auth.json" not in call["files"]
    agent_dir = call["env"]["PI_CODING_AGENT_DIR"]
    assert agent_dir.startswith(str(env.services.config.runtime_dir))
    assert token not in (tmp_path / agent_dir / "models.json").read_text()
    assert provider.received[0][0]["x-api-key"] == "sk-real-secret"
    with env.services.transaction() as db:
        (used,) = facts_of(db, "ModelUsed")
        session = db.scalars(select(SessionRow)).one()
        assert isinstance(used, ModelUsed)
        assert used.session_id == session.id
        assert (session.model_calls, session.model_tokens) == (1, 155)
    assert gateway.lookup(token) is None
    async with httpx.AsyncClient() as client:
        refused = await client.post(
            f"http://127.0.0.1:{env.services.config.gateway_port}/v1/messages",
            headers={"x-api-key": token},
            json={},
        )
    assert refused.status_code == 401


async def test_a_failed_agent_directory_fails_the_step(live):
    env, _gateway, _provider = live

    def broken(*_):
        msg = "disk full"
        raise OSError(msg)

    env.runner._with_gateway = broken
    step_id = setup_step(env.services)
    env.scenario({"execute": [{}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "failed")

    with env.services.transaction() as db:
        (failed,) = facts_of(db, "StepFailed")
        assert isinstance(failed, StepFailed)
        assert "gateway set-up failed" in failed.error
        assert db.scalars(select(SessionRow)).one().state == "failed"


async def test_the_flag_off_leaves_the_env_as_it_was(
    make_services, tmp_path, monkeypatch
):
    services = make_services()
    runner = SessionRunner(services, {"development": EchoApp()})
    env = RunnerEnv(services, runner, EchoApp(), tmp_path, monkeypatch)
    step_id = setup_step(services)
    specs = []
    real = runner_module.run_pi

    async def spy(spec, *args):
        specs.append(spec)
        return await real(spec, *args)

    monkeypatch.setattr(runner_module, "run_pi", spy)
    env.scenario({"execute": [{}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    (spec,) = specs
    assert not {"PI_CODING_AGENT_DIR", "ROBOT_MODEL_TOKEN"} & set(spec.env)
    assert not list((services.config.runtime_dir / "artifacts").rglob("pi-agent"))
