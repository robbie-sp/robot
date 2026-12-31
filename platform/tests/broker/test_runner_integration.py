import json
from datetime import UTC, datetime
from typing import Any

from reader_support import StubReader, batch, raw
from session_support import EchoApp, RunnerEnv, facts_of, subscriber_runner
from sqlalchemy import select
from trust_support import arrive, note_for, set_threshold
from work_support import add_tasks, create_project, start_step

from core.broker import Broker, ToolCalled
from core.history import FactContext, FactRow, payload_of
from core.inbox import NoteAnswerRequested, NoteRow
from core.policy import trust_level
from core.route import RequestHeld, RequestRow
from core.work import ProjectRow, StepRow, TaskRow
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
                TaskRow.project_id == project_id, TaskRow.closing.is_(False)
            )
        ).one()
        return start_step(db, router, project_id, task_id=task_id, kind="execute")


def project_id_of(services):
    """The id of the one Project `setup_step` made."""
    with services.transaction() as db:
        return db.scalars(select(ProjectRow.id)).one()


def make_env(make_services, tmp_path, monkeypatch, broker, **config):
    services = make_services(**config)
    runner = SessionRunner(
        services,
        {"development": EchoApp()},
        subscriber_runner(services),
        broker(services),
    )
    return RunnerEnv(services, runner, EchoApp(), tmp_path, monkeypatch)


async def test_fake_pi_uses_the_broker(make_services, tmp_path, monkeypatch):
    env = make_env(make_services, tmp_path, monkeypatch, Broker, broker_enabled=True)
    step_id = setup_step(env.services)
    project_id = project_id_of(env.services)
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
                            "args": {
                                "type": "build",
                                "title": "N",
                                "project_id": project_id,
                            },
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
                        {
                            "tool": "create_task",
                            "args": {"type": "build", "project_id": project_id},
                        },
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


async def test_unknown_reading_is_stamped_end_to_end(
    make_services, tmp_path, monkeypatch
):
    env = make_env(make_services, tmp_path, monkeypatch, Broker, broker_enabled=True)
    step_id = setup_step(env.services)
    project_id = project_id_of(env.services)
    with env.services.transaction() as db:
        db.add(
            FactRow(
                type="ItemArrived",
                at=datetime.now(UTC),
                principal="source:github",
                app="development",
                payload={"trust_level": "unknown"},
            )
        )
    replies = tmp_path / "replies.json"
    env.scenario(
        {
            "execute": [
                {
                    "broker_replies_file": str(replies),
                    "broker_calls": [
                        {"tool": "read_history", "args": {"types": ["ItemArrived"]}},
                        {
                            "tool": "create_task",
                            "args": {
                                "type": "build",
                                "title": "N",
                                "project_id": project_id,
                            },
                        },
                    ],
                }
            ]
        }
    )
    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")
    with env.services.transaction() as db:
        stamps = db.scalars(
            select(FactRow.payload).where(
                FactRow.type == "TaskCreateRequested",
                FactRow.principal == "session:development",
            )
        ).all()
        lowered = db.scalars(
            select(FactRow.id).where(FactRow.type == "SessionTrustLowered")
        ).all()
    assert [p["source_trust"] for p in stamps] == ["unknown"]
    assert len(lowered) == 1


def read_then_create(replies, project_id, *, read):
    read_items = {"tool": "read_history", "args": {"types": ["ItemArrived"]}}
    calls: list[dict[str, Any]] = [read_items] if read else []
    calls.append(
        {
            "tool": "create_task",
            "args": {"type": "build", "title": "N", "project_id": project_id},
        }
    )
    return {"execute": [{"broker_replies_file": str(replies), "broker_calls": calls}]}


def raise_trust_note(services, request_id):
    manager = FactContext(principal="manager:development", app="development")
    with services.transaction() as db:
        services.router.submit(db, note_for(db, request_id), manager)


async def test_unknown_reading_then_create_task_is_held_for_trust(
    make_services, tmp_path, monkeypatch
):
    env = make_env(make_services, tmp_path, monkeypatch, Broker, broker_enabled=True)
    step_id = setup_step(env.services)
    with env.services.transaction() as db:
        set_threshold(db, "trusted")
        arrive(db, originator="friend")
    env.scenario(
        read_then_create(
            tmp_path / "replies.json", project_id_of(env.services), read=True
        )
    )

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    with env.services.transaction() as db:
        held = db.scalars(
            select(RequestRow).where(
                RequestRow.state == "held", RequestRow.type == "TaskCreateRequested"
            )
        ).one()
        titles = db.scalars(select(TaskRow.title)).all()
        request_id = held.id
    assert "N" not in titles
    raise_trust_note(env.services, request_id)
    with env.services.transaction() as db:
        note = db.scalars(select(NoteRow).where(NoteRow.request_id == request_id)).one()
        note_id = note.id
        assert "approve_and_trust" in [r["id"] for r in note.responses]
        env.services.router.submit(
            db,
            NoteAnswerRequested(note_id=note_id, response="approve_and_trust"),
            FactContext(principal="owner"),
        )
        assert "N" in db.scalars(select(TaskRow.title)).all()
        assert trust_level(db, "github", "friend", verified=True) == "trusted"


async def test_a_session_that_reads_nothing_is_not_held(
    make_services, tmp_path, monkeypatch
):
    env = make_env(make_services, tmp_path, monkeypatch, Broker, broker_enabled=True)
    step_id = setup_step(env.services)
    with env.services.transaction() as db:
        set_threshold(db, "trusted")
    env.scenario(
        read_then_create(
            tmp_path / "replies.json", project_id_of(env.services), read=False
        )
    )

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    with env.services.transaction() as db:
        assert "N" in db.scalars(select(TaskRow.title)).all()


async def test_with_the_broker_off_nothing_is_held_for_trust(
    make_services, tmp_path, monkeypatch
):
    env = make_env(make_services, tmp_path, monkeypatch, lambda _s: None)
    step_id = setup_step(env.services)
    with env.services.transaction() as db:
        set_threshold(db, "internal")
    env.scenario({"execute": [{}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    with env.services.transaction() as db:
        held = db.scalars(select(FactRow).where(FactRow.type == "RequestHeld"))
        assert not any(
            isinstance(p := payload_of(row), RequestHeld) and p.below_trust
            for row in held
        )


async def test_sweep_then_read_then_create_task_is_held_for_trust(
    make_services, tmp_path, monkeypatch
):
    env = make_env(make_services, tmp_path, monkeypatch, Broker, broker_enabled=True)
    step_id = setup_step(env.services)
    project_id = project_id_of(env.services)
    runtime = env.services.apps["development"].runtime
    monkeypatch.setattr(
        runtime,
        "readers",
        [
            StubReader(
                [
                    batch(
                        raw("c1", originator="friend"),
                        app="development",
                        project_id=None,
                        task_id=None,
                    )
                ]
            )
        ],
    )
    with env.services.transaction() as db:
        set_threshold(db, "trusted")
    replies = tmp_path / "replies.json"
    calls = [
        {"tool": "sweep", "args": {}},
        {"tool": "read_history", "args": {"types": ["ItemArrived"]}},
        {
            "tool": "create_task",
            "args": {"type": "build", "title": "N", "project_id": project_id},
        },
    ]
    env.scenario(
        {"execute": [{"broker_replies_file": str(replies), "broker_calls": calls}]}
    )

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    answers = json.loads(replies.read_text())
    sweep = json.loads(answers[0]["result"]["content"][0]["text"])
    assert sweep["new_items"] == 1
    assert "body" not in json.dumps(sweep)
    with env.services.transaction() as db:
        held = db.scalars(
            select(RequestRow).where(
                RequestRow.state == "held", RequestRow.type == "TaskCreateRequested"
            )
        ).one()
        assert held is not None
        assert "N" not in db.scalars(select(TaskRow.title)).all()
