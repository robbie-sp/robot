import json

from session_support import EchoApp, RunnerEnv, facts_of
from sqlalchemy import select
from work_support import add_tasks, create_project, start_step

from core.broker import Broker, ToolCalled
from core.history import FactRow
from core.route import RequestRow
from core.work import StepRow, TaskRow
from core.work.sessions.runner import SessionRunner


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


def make_env(make_services, tmp_path, monkeypatch, broker, **config):
    services = make_services(**config)
    runner = SessionRunner(services, {"development": EchoApp()}, broker(services))
    return RunnerEnv(services, runner, EchoApp(), tmp_path, monkeypatch)


async def test_fake_pi_uses_the_broker(make_services, tmp_path, monkeypatch):
    env = make_env(make_services, tmp_path, monkeypatch, Broker, broker_enabled=True)
    step_id = setup_step(env.services)
    replies = tmp_path / "replies.json"
    env.scenario(
        {
            "execute": [
                {
                    "broker_replies_file": str(replies),
                    "broker_calls": [
                        {"tool": "read_history", "args": {"limit": 5}},
                        {
                            "tool": "create_task",
                            "args": {"type": "build", "title": "N"},
                        },
                        {
                            "tool": "stage_deliverable",
                            "args": {
                                "kind": "pr",
                                "title": "T",
                                "body": "b",
                                "gate": "merge_pr",
                            },
                        },
                        {"tool": "create_task", "args": {"type": "build"}},
                    ],
                }
            ]
        }
    )

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    answers = json.loads(replies.read_text())
    assert [a["result"]["isError"] for a in answers] == [False, False, False, True]
    assert json.loads(answers[2]["result"]["content"][0]["text"])["held"] is True
    with env.services.transaction() as db:
        called = facts_of(db, "ToolCalled")
        assert [(c.tool, c.outcome) for c in called if isinstance(c, ToolCalled)] == [
            ("read_history", "ok"),
            ("create_task", "ok"),
            ("stage_deliverable", "ok"),
            ("create_task", "error"),
        ]
        rows = db.scalars(select(FactRow).where(FactRow.type == "ToolCalled")).all()
        assert {r.step_id for r in rows} == {step_id}
        assert {r.principal for r in rows} == {"session:development"}
    assert not list((env.services.config.runtime_dir / "broker").glob("*.sock"))


async def test_flag_off_has_no_socket(make_services, tmp_path, monkeypatch):
    env = make_env(make_services, tmp_path, monkeypatch, lambda _s: None)
    step_id = setup_step(env.services)
    env.scenario({"execute": [{}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    assert not (env.services.config.runtime_dir / "broker").exists()
    with env.services.transaction() as db:
        assert not facts_of(db, "ToolCalled")


async def test_failed_open_still_starts_the_session(
    make_services, tmp_path, monkeypatch
):
    class Broken(Broker):
        async def open(self, session_id):
            msg = "no socket"
            raise OSError(msg)

    env = make_env(make_services, tmp_path, monkeypatch, Broken, broker_enabled=True)
    step_id = setup_step(env.services)
    env.scenario({"execute": [{}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")
