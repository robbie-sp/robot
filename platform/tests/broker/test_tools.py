import json

import pytest
from sqlalchemy import select

from core.broker import (
    DeliverableStaged,
    DomainRequestPublished,
    ToolCalled,
    UnknownToolError,
    dispatch,
)
from core.history import FactRow
from core.policy import SCOPE
from core.route import RequestRow


def call(env, tool, session=None, **args):
    return dispatch(env.services, session or env.session, tool, args)


def test_read_history_pages_and_filters(env):
    first = call(env, "read_history", types=["TaskCreated"], limit=1)
    assert not first.is_error
    (fact,) = first.data["facts"]
    assert fact["type"] == "TaskCreated"
    again = call(env, "read_history", after_id=fact["id"], types=["TaskCreated"])
    assert [f["id"] for f in again.data["facts"]] != [fact["id"]]
    assert all(f["id"] > fact["id"] for f in again.data["facts"])


def test_read_history_caps_at_200(env):
    result = call(env, "read_history", limit=10_000)
    assert len(result.data["facts"]) <= 200
    assert call(env, "read_history", limit=0).is_error


def test_read_history_refuses_other_apps_facts(env):
    with env.services.transaction() as db:
        db.add(
            FactRow(
                type="NoteRaiseRequested",
                at=__import__("datetime").datetime.now(__import__("datetime").UTC),
                principal="manager:other",
                app="other",
                payload={},
            )
        )
    result = call(env, "read_history")
    apps = {f["app"] for f in result.data["facts"]}
    assert apps <= {"development", None}


def test_create_task_is_of_the_sessions_app(env):
    result = call(env, "create_task", type="build", title="Follow-up")
    assert not result.is_error
    (created,) = [
        row for row in env.rows("TaskCreated") if row.id == result.data["task_id"]
    ]
    assert created.app == "development"
    (request,) = env.session_rows("TaskCreateRequested")
    assert request.principal == "session:development"
    assert request.task_id == env.session.task_id
    assert request.step_id == env.session.step_id
    (called,) = [f for f in env.facts("ToolCalled") if f.tool == "create_task"]
    assert called == ToolCalled(
        tool="create_task", outcome="ok", detail=None, session_id=env.session.session_id
    )


def test_a_session_cannot_name_its_app(env):
    result = call(env, "create_task", type="build", title="x", app="echo")
    assert result.is_error
    assert "app" in result.data["error"]
    assert not env.session_rows("TaskCreateRequested")
    (called,) = env.facts("ToolCalled")
    assert called.outcome == "error"


def test_create_task_unknown_type_errors_and_is_recorded(env):
    result = call(env, "create_task", type="nonsense", title="x")
    assert result.is_error
    assert not env.session_rows("TaskCreateRequested")
    (called,) = env.facts("ToolCalled")
    assert called.outcome == "error"
    assert "nonsense" in called.detail


def test_publish_domain_request(env):
    result = call(
        env, "publish_domain_request", need="school form", content={"due": "friday"}
    )
    assert not result.is_error
    assert env.facts("DomainRequestPublished") == [
        DomainRequestPublished(need="school form", content={"due": "friday"})
    ]


def test_stage_deliverable_held_at_always_ask(env):
    result = call(
        env,
        "stage_deliverable",
        kind="pr",
        title="T",
        body="body",
        gate="merge_pr",
    )
    assert not result.is_error
    assert result.data["held"] is True
    assert not env.facts("DeliverableStaged")
    with env.services.transaction() as db:
        state = db.scalars(
            select(RequestRow.state).where(RequestRow.id == result.data["request_id"])
        ).one()
    assert state == "held"
    (called,) = env.facts("ToolCalled")
    assert (called.outcome, called.detail) == ("ok", "held")


def test_stage_deliverable_writes_artifact(env):
    env.set_level("merge_pr", "act_silently")
    result = call(
        env, "stage_deliverable", kind="pr", title="T", body="the body", gate="merge_pr"
    )
    assert result.data == {"request_id": result.data["request_id"]}
    (staged,) = env.facts("DeliverableStaged")
    assert isinstance(staged, DeliverableStaged)
    assert open(staged.artifact_path).read() == "the body"  # noqa: PTH123, SIM115
    assert f"deliverables/{result.data['request_id']}/" in staged.artifact_path


def test_stage_deliverable_unknown_gate(env):
    result = call(
        env, "stage_deliverable", kind="pr", title="T", body="b", gate="nonesuch"
    )
    assert result.is_error
    assert not env.rows("DeliverableStageRequested")


def test_denied_call_leaves_only_tool_called(env, monkeypatch):
    monkeypatch.setitem(SCOPE, "DomainRequestPublishRequested", frozenset({"owner"}))
    result = call(env, "publish_domain_request", need="n")
    assert result.is_error
    assert result.data["error"].startswith("denied")
    assert not env.rows("DomainRequestPublishRequested")
    (called,) = env.facts("ToolCalled")
    assert called.outcome == "denied"
    assert called.session_id == env.session.session_id


def test_handler_error_leaves_tool_called_error(env, monkeypatch):
    router = env.services.router
    key = next(
        k for k in router._handlers if k.__name__ == "DomainRequestPublishRequested"
    )

    def boom(*_args):
        msg = "handler broke"
        raise RuntimeError(msg)

    monkeypatch.setitem(router._handlers, key, boom)
    result = call(env, "publish_domain_request", need="n")
    assert result.is_error
    assert not env.rows("DomainRequestPublishRequested")
    (called,) = env.facts("ToolCalled")
    assert called.outcome == "error"
    assert "handler broke" in called.detail
    assert not call(env, "read_history").is_error


def test_unknown_tool_raises_and_is_recorded(env):
    with pytest.raises(UnknownToolError):
        call(env, "rm_rf")
    (called,) = env.facts("ToolCalled")
    assert (called.tool, called.outcome) == ("rm_rf", "error")


def test_result_data_is_json(env):
    json.dumps(call(env, "read_history").data)
