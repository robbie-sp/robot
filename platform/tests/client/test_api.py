import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from race_support import Interloper
from reader_support import RaisingReader, StubReader, batch, raw
from sqlalchemy import select
from starlette.websockets import WebSocketDisconnect
from work_support import (
    FIXTURE_APPS,
    add_tasks,
    append_fact,
    create_project,
    create_projectless_task,
    start_step,
)

from core.client import restart
from core.client.app import HELLO, create_app
from core.client.openapi import schema_json
from core.config import Config
from core.history import FactContext, FactRow, Stopped, payload_of
from core.inbox import (
    NoteClearRequested,
    NoteRaiseRequested,
    NoteRequest,
    NoteResponse,
    NoteRow,
    handlers,
)
from core.policy import AutonomyRow
from core.route import RequestNotHeld
from core.sources import SweepRequested
from core.tools.github import GitHubError
from core.wiring import build_core
from core.work import (
    PlanChangeInvalid,
    ProjectCompleteRequested,
    SessionRow,
    StepDone,
)
from development import documents

BASE_URL = "http://127.0.0.1:8765"
WS_URL = "ws://127.0.0.1:8765/api/ws"
MANAGER = FactContext(principal="manager:development", app="development")
REPO_FIELD = {"name": "repo", "label": "Repository", "choices": ["robbie-sp/robot"]}
RESTART_NOW = NoteResponse(
    id="restart_now",
    label="Restart now",
    request=NoteRequest(type="CoreRestartRequested", payload={}),
    starts="Core restarts",
)


def manager_note(core, *response_ids, responses=()):
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind=None,
                title="Restart?",
                body_md="Core changed.",
                responses=[
                    *responses,
                    *(NoteResponse(id=r, label=r) for r in response_ids),
                ],
            ),
            MANAGER,
        )
        return db.scalars(select(NoteRow.id).order_by(NoteRow.id.desc())).first()


def fact_types(core):
    with core.services.transaction() as db:
        return list(db.scalars(select(FactRow.type).order_by(FactRow.id)))


async def test_apps_lists_note_fields(api):
    r = await api.get("/api/apps")
    assert r.status_code == 200
    assert r.json() == [
        {
            "name": "development",
            "note_fields": [REPO_FIELD],
            "front_door": False,
            "task_types": ["build"],
            "tasks_need_project": True,
        },
        {
            "name": "noticeboard",
            "note_fields": [REPO_FIELD],
            "front_door": True,
            "task_types": [],
            "tasks_need_project": False,
        },
    ]


async def test_raise_note_new_project(api, core):
    r = await api.post(
        "/api/notes",
        json={"text": "Project: x\nmore", "subject": {"repo": "robbie-sp/robot"}},
    )
    assert r.status_code == 200
    note = r.json()
    assert note["title"] == "Project: x"
    assert note["body_md"] == "Project: x\nmore"
    assert note["kind"] is None
    assert note["state"] == "open"
    with core.services.transaction() as db:
        raised = db.scalars(select(FactRow).where(FactRow.type == "NoteRaised")).one()
        assert raised.payload["subject"] == {"repo": "robbie-sp/robot"}


async def test_raise_two_notes(api):
    ids = []
    for text in ("Project: one", "Project: two"):
        r = await api.post(
            "/api/notes", json={"text": text, "subject": {"repo": "robbie-sp/robot"}}
        )
        assert r.status_code == 200
        assert r.json()["title"] == text
        ids.append(r.json()["id"])
    assert ids[0] != ids[1]


@pytest.mark.parametrize("text", ["", "   \n  "])
async def test_raise_note_blank_text_400(api, text):
    r = await api.post(
        "/api/notes", json={"text": text, "subject": {"repo": "robbie-sp/robot"}}
    )
    assert r.status_code == 400


async def test_raise_note_bad_repo_400(api, core):
    before = fact_types(core)
    r = await api.post(
        "/api/notes", json={"text": "x", "subject": {"repo": "other/repo"}}
    )
    assert r.status_code == 400
    assert fact_types(core) == before


async def test_raise_note_without_target_400(api):
    r = await api.post("/api/notes", json={"text": "x"})
    assert r.status_code == 400


async def test_raise_note_about_project(api, dev_state):
    r = await api.post(
        "/api/notes", json={"text": "Change", "project_id": dev_state["project_id"]}
    )
    assert r.status_code == 200
    assert r.json()["target_project_id"] == dev_state["project_id"]


async def test_notes_carry_their_project_title(api, core, dev_state):
    project_id, task_id = dev_state["project_id"], dev_state["task_id"]
    title = (await api.get(f"/api/projects/{project_id}")).json()["title"]
    about = (
        await api.post("/api/notes", json={"text": "Change", "project_id": project_id})
    ).json()
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind="info",
                title="For task",
                body_md="x",
                task_id=task_id,
                responses=[NoteResponse(id="ack", label="Ack")],
            ),
            MANAGER,
        )
        for_task = db.scalars(select(NoteRow.id).order_by(NoteRow.id.desc())).first()
    plain = manager_note(core, "ack")
    new_project = (
        await api.post(
            "/api/notes",
            json={"text": "New", "subject": {"repo": "robbie-sp/robot"}},
        )
    ).json()
    listed = {n["id"]: n for n in (await api.get("/api/notes")).json()}
    assert listed[about["id"]]["project_title"] == title
    assert about["project_title"] == title
    assert listed[for_task]["project_title"] == title
    assert listed[plain]["project_title"] is None
    assert listed[new_project["id"]]["project_title"] is None
    got = (await api.get(f"/api/notes/{about['id']}")).json()
    assert got["project_title"] == title


async def test_notes_carry_their_task_title(api, core, dev_state):
    task_id = dev_state["task_id"]
    title = (await api.get(f"/api/tasks/{task_id}")).json()["title"]
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind="info",
                title="For task",
                body_md="x",
                task_id=task_id,
                responses=[NoteResponse(id="ack", label="Ack")],
            ),
            MANAGER,
        )
        for_task = db.scalars(select(NoteRow.id).order_by(NoteRow.id.desc())).first()
    plain = manager_note(core, "ack")

    listed = {n["id"]: n for n in (await api.get("/api/notes")).json()}

    assert listed[for_task]["task_title"] == title
    assert listed[plain]["task_title"] is None


async def test_notes_filter_by_state(api, core):
    open_id = manager_note(core, "ack")
    cleared_id = manager_note(core, "ack")
    with core.services.transaction() as db:
        core.services.router.submit(
            db, NoteClearRequested(note_id=cleared_id, reason="done"), MANAGER
        )
    open_notes = (await api.get("/api/notes")).json()
    all_notes = (await api.get("/api/notes", params={"state": "all"})).json()
    assert [n["id"] for n in open_notes] == [open_id]
    assert {n["id"] for n in all_notes} == {open_id, cleared_id}


async def test_get_note_and_404(api, core):
    note_id = manager_note(core, "ack")
    assert (await api.get(f"/api/notes/{note_id}")).json()["id"] == note_id
    assert (await api.get("/api/notes/9999")).status_code == 404


async def test_answer_note(api, core):
    note_id = manager_note(core, "ack")
    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "ack"})
    assert r.status_code == 200
    assert r.json()["state"] == "answered"
    assert r.json()["answer"] == {"response": "ack", "text": None}


async def test_answer_cleared_note_409(api, core, dev_state):
    note_id = manager_note(core, "ack")
    with core.services.transaction() as db:
        core.services.router.submit(
            db, NoteClearRequested(note_id=note_id, reason="done"), MANAGER
        )
    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "ack"})
    assert r.status_code == 409


async def test_answer_unknown_response_400(api, core):
    note_id = manager_note(core, "ack")
    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "nope"})
    assert r.status_code == 400


async def test_answer_unknown_note_404(api):
    r = await api.post("/api/notes/9999/answer", json={"response": "ack"})
    assert r.status_code == 404


async def test_answer_restart_now_submits_restart(api, core, monkeypatch):
    calls = []
    monkeypatch.setattr(restart, "perform", lambda *args: calls.append(args[0]))
    note_id = manager_note(core, "later", responses=[RESTART_NOW])
    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "restart_now"})
    assert r.status_code == 200
    assert calls == [core.services.config.checkout_dir]
    assert "CoreRestartRequested" in fact_types(core)


async def test_answer_without_request_does_not_restart(api, core, monkeypatch):
    monkeypatch.setattr(restart, "perform", lambda *_: pytest.fail("restarted"))
    note_id = manager_note(core, "restart_now")
    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "restart_now"})
    assert r.status_code == 200
    assert "CoreRestartRequested" not in fact_types(core)


async def test_answer_later_does_not_restart(api, core, monkeypatch):
    monkeypatch.setattr(restart, "perform", lambda *_: pytest.fail("restarted"))
    note_id = manager_note(core, "later", responses=[RESTART_NOW])
    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "later"})
    assert r.status_code == 200


async def test_core_restart_endpoint(api, core, monkeypatch):
    calls = []
    monkeypatch.setattr(restart, "perform", lambda *args: calls.append(args[0]))
    r = await api.post("/api/core/restart")
    assert r.status_code == 200
    assert len(calls) == 1
    assert "CoreRestartRequested" in fact_types(core)


@pytest.mark.parametrize(
    ("error", "status"),
    [(PlanChangeInvalid, 409), (RequestNotHeld, 409), (GitHubError, 502)],
)
async def test_owner_facing_errors_have_a_status_and_message(
    api, core, monkeypatch, error, status
):
    def refuse(*_args):
        msg = f"{error.__name__} says why"
        raise error(msg)

    monkeypatch.setattr(core.services.router, "submit", refuse)

    response = await api.post("/api/sources/github/sweep")

    assert response.status_code == status
    assert response.json() == {"detail": f"{error.__name__} says why"}


async def test_health_reports_stopped_subscribers(api, core):
    assert (await api.get("/api/health")).json()["stopped"] == {}

    core.subscribers.stopped["manager:development"] = Stopped(
        error="TaskNotOpen: task 3", fact_id=7
    )

    response = await api.get("/api/health")
    assert response.status_code == 200
    assert response.json()["stopped"] == {
        "manager:development": {"error": "TaskNotOpen: task 3", "fact_id": 7}
    }


async def test_health_reports_sweep_and_sessions(api, core, dev_state):
    assert (await api.get("/api/health")).json()["sweep"] == {
        "last_ok_at": None,
        "last_error": None,
        "last_error_at": None,
        "failing_since": None,
    }
    core.services.sweep_health.record([], datetime(2026, 11, 28, 9, tzinfo=UTC))
    core.services.sweep_health.record(
        ["github: HTTP 502", "mail: down"], datetime(2026, 11, 28, 10, tzinfo=UTC)
    )

    health = (await api.get("/api/health")).json()

    assert health["sweep"] == {
        "last_ok_at": "2026-11-28T09:00:00Z",
        "last_error": "github: HTTP 502; mail: down",
        "last_error_at": "2026-11-28T10:00:00Z",
        "failing_since": "2026-11-28T10:00:00Z",
    }
    with core.services.transaction() as db:
        session = db.scalars(select(SessionRow)).one()
    (running,) = health["sessions"]
    assert (running["id"], running["step_id"]) == (session.id, dev_state["step_id"])
    assert datetime.fromisoformat(running["started_at"]) == session.started_at


async def test_health_reports_a_restart_draining(api, core):
    assert (await api.get("/api/health")).json()["draining"] is False

    core.services.restart.draining = True

    assert (await api.get("/api/health")).json()["draining"] is True


async def test_skip_a_fact_a_subscriber_stopped_on(api, core):
    manager_note(core, "ok")
    with core.services.transaction() as db:
        last = db.scalars(select(FactRow.id).order_by(FactRow.id.desc())).first()
    stopped = Stopped(error="boom", fact_id=last)
    core.subscribers.stopped["manager:noticeboard"] = stopped
    skip_url = "/api/subscribers/manager:noticeboard/skip"

    wrong = await api.post(skip_url, json={"fact_id": last - 1})
    assert wrong.status_code == 409
    assert core.subscribers.stopped == {"manager:noticeboard": stopped}

    loops = asyncio.create_task(core.subscribers.run())
    try:
        await asyncio.sleep(0)
        response = await api.post(skip_url, json={"fact_id": last})
    finally:
        loops.cancel()
    assert response.status_code == 200
    assert core.subscribers.stopped == {}
    assert "SubscriberSkipped" in fact_types(core)


def stub_readers(core, monkeypatch, *readers):
    apps = {
        "development": SimpleNamespace(runtime=SimpleNamespace(readers=list(readers)))
    }
    monkeypatch.setattr(core.services, "apps", apps, raising=False)


async def test_sweep_endpoint_submits_request(api, core):
    r = await api.post("/api/sources/github/sweep")
    assert r.status_code == 200
    assert r.json() == {"new_items": 0, "errors": []}
    with core.services.transaction() as db:
        row = db.scalars(select(FactRow).where(FactRow.type == "SweepRequested")).one()
        assert (row.principal, row.app) == ("owner", None)
        assert payload_of(row) == SweepRequested()


async def test_sweep_endpoint_returns_new_items_and_errors(api, core, monkeypatch):
    stub_readers(
        core,
        monkeypatch,
        StubReader(
            [
                batch(
                    raw("c1"),
                    raw("c2"),
                    app="development",
                    project_id=None,
                    task_id=None,
                )
            ]
        ),
        RaisingReader(),
    )
    r = await api.post("/api/sources/github/sweep")
    assert r.json() == {"new_items": 2, "errors": ["github: channel down"]}
    assert core.services.sweep_health.last_error == "github: channel down"


async def test_projects_list_and_detail(api, dev_state):
    (listed,) = (await api.get("/api/projects")).json()
    assert listed["id"] == dev_state["project_id"]
    detail = (await api.get(f"/api/projects/{dev_state['project_id']}")).json()
    assert [t["title"] for t in detail["tasks"]] == [
        "One",
        "Project review: refactor and pitfalls",
    ]
    assert detail["tasks"][0]["current_step_kind"] == "plan"
    (plan_step,) = detail["plan_steps"]
    assert (plan_step["kind"], plan_step["task_id"]) == ("plan", None)
    assert (await api.get("/api/projects/9999")).status_code == 404


async def test_project_details_name_the_repo(api, dev_state):
    project_id = dev_state["project_id"]
    (listed,) = (await api.get("/api/projects")).json()
    detail = (await api.get(f"/api/projects/{project_id}")).json()
    for project in (listed, detail):
        assert project["details"] == [
            {"label": "Repo", "value": "robbie-sp/robot", "url": None}
        ]
        assert not {"slug", "repo", "base_branch"} & project.keys()


async def test_task_details_carry_the_pr_link(api, core, dev_state):
    task_id = dev_state["task_id"]
    url = "https://github.com/robbie-sp/robot/pull/1"
    branch = {"label": "Branch", "value": "dev/attended/1-one", "url": None}
    before = (await api.get(f"/api/tasks/{task_id}")).json()
    assert before["details"] == [branch]
    project_id = dev_state["project_id"]
    with core.services.transaction() as db:
        execute = start_step(
            db, core.services.router, project_id, task_id, kind="execute"
        )
        result = {"status": "done", "summary": "s", "pr_number": 1, "pr_url": url}
        append_fact(
            db, StepDone(step_id=execute, result=result), project_id, task_id, execute
        )

    detail = (await api.get(f"/api/tasks/{task_id}")).json()
    listed = next(t for t in (await api.get("/api/tasks")).json() if t["id"] == task_id)

    pr = {"label": "PR", "value": "#1", "url": url}
    assert detail["details"] == [branch, pr]
    assert listed["details"] == [branch, pr]
    assert not {"branch", "pr_number", "pr_url"} & detail.keys()
    assert not {"branch", "pr_number", "pr_url"} & listed.keys()


async def test_tasks_list_filters_by_state(api, dev_state):
    all_tasks = (await api.get("/api/tasks")).json()
    active = (await api.get("/api/tasks", params={"state": "active"})).json()
    assert len(all_tasks) == 2
    assert [t["id"] for t in active] == [dev_state["task_id"]]


async def test_task_detail_includes_steps_and_facts(api, dev_state):
    r = await api.get(f"/api/tasks/{dev_state['task_id']}")
    assert r.status_code == 200
    detail = r.json()
    (step,) = detail["steps"]
    assert step["id"] == dev_state["step_id"]
    assert step["kind"] == "plan"
    (session,) = step["sessions"]
    assert session["state"] == "running"
    assert detail["facts"][0]["type"] == "TaskCreated"
    assert "StepCreated" in [f["type"] for f in detail["facts"]]
    assert [r["type"] for r in detail["requests"]] == ["StepStartRequested"]
    assert detail["items"] == []
    assert detail["notes"] == []


async def test_task_detail_404(api):
    assert (await api.get("/api/tasks/9999")).status_code == 404


async def test_abandon_task(api, dev_state):
    task_id = dev_state["task_id"]
    r = await api.post(f"/api/tasks/{task_id}/abandon", json={"reason": "no"})
    assert r.status_code == 200
    assert (await api.get(f"/api/tasks/{task_id}")).json()["state"] == "abandoned"
    again = await api.post(f"/api/tasks/{task_id}/abandon", json={})
    assert again.status_code == 409


async def test_abandon_unknown_task_404(api):
    assert (await api.post("/api/tasks/9999/abandon", json={})).status_code == 404


async def test_abandon_project(api, dev_state):
    project_id = dev_state["project_id"]
    r = await api.post(f"/api/projects/{project_id}/abandon", json={"reason": "no"})
    assert r.status_code == 200
    assert r.json()["state"] == "abandoned"


async def test_session_log_404_without_session(api):
    assert (await api.get("/api/sessions/9999/log")).status_code == 404


def session_dir_of(core, dev_state):
    """Return the artifacts directory of the Step's Session, and the Session's id."""
    with core.services.transaction() as db:
        session = db.scalars(
            select(SessionRow).where(SessionRow.step_id == dev_state["step_id"])
        ).one()
        return (
            core.services.config.runtime_dir
            / "artifacts"
            / "sessions"
            / session.run_id,
            session.id,
        )


async def test_session_log_condensed(api, core, dev_state):
    session_dir, session_id = session_dir_of(core, dev_state)
    session_dir.mkdir(parents=True)
    events = [
        {
            "type": "message_end",
            "message": {
                "role": "assistant",
                "content": [{"type": "text", "text": "Hi"}],
            },
        }
    ]
    (session_dir / "events.jsonl").write_text(
        "\n".join(json.dumps(e) for e in events) + "\n"
    )
    r = await api.get(f"/api/sessions/{session_id}/log")
    assert r.json() == [{"kind": "text", "text": "Hi", "tool": None}]


def test_ws_receives_fact(core):
    notifier = core.notifier
    with TestClient(core.app, base_url=BASE_URL) as client:
        assert client.portal is not None
        running = client.portal.start_task_soon(notifier.run)
        try:
            with client.websocket_connect(WS_URL) as ws:
                posted = client.post(
                    "/api/notes",
                    json={"text": "Project: x", "subject": {"repo": "robbie-sp/robot"}},
                )
                note_id = posted.json()["id"]
                messages = [ws.receive_json() for _ in range(5)]
        finally:
            running.cancel()
    raised = next(m for m in messages if m["fact_type"] == "NoteRaised")
    assert raised["note_id"] == note_id
    assert set(raised) == {"fact_type", "fact_id", "project_id", "task_id", "note_id"}


async def test_static_ui_served_when_dist_exists(core, tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>desk</html>")
    app = create_app(core.services, core.notifier, {}, ui_dist=dist)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        assert (await c.get("/")).text == "<html>desk</html>"
        assert (await c.get("/api/apps")).status_code == 200


async def test_ui_shell_is_revalidated_and_hashed_assets_cached(core, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>desk</html>")
    (dist / "manifest.webmanifest").write_text("{}")
    (dist / "assets" / "index-abc123.js").write_text("x")
    app = create_app(core.services, core.notifier, {}, ui_dist=dist)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        for path in ("/", "/index.html", "/manifest.webmanifest"):
            assert (await c.get(path)).headers["cache-control"] == "no-cache", path
        asset = await c.get("/assets/index-abc123.js")
        assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert "cache-control" not in (await c.get("/api/apps")).headers


async def test_no_static_ui_without_dist(core, tmp_path):
    app = create_app(core.services, core.notifier, {}, ui_dist=tmp_path / "missing")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        assert (await c.get("/")).status_code == 404


def test_openapi_schema_is_deterministic():
    first = schema_json()
    assert first == schema_json()
    assert json.loads(first)["paths"]["/api/notes"]
    assert first == json.dumps(json.loads(first), indent=2, sort_keys=True)


async def test_ws_first_message_is_hello(core):
    with (
        TestClient(core.app, base_url=BASE_URL) as client,
        client.websocket_connect(WS_URL) as ws,
    ):
        assert ws.receive_json() == {"fact_type": "Hello"}


@pytest.mark.parametrize(
    ("origin", "status"),
    [
        ("http://evil.example", 403),
        ("null", 403),
        ("http://localhost:9999", 403),
        ("http://127.0.0.1:8765", 200),
        ("http://localhost:8765", 200),
        (None, 200),
    ],
)
async def test_post_origin_check(api, origin, status):
    headers = {} if origin is None else {"Origin": origin}
    r = await api.post("/api/sources/github/sweep", headers=headers)
    assert r.status_code == status


async def test_get_ignores_origin(api):
    r = await api.get("/api/apps", headers={"Origin": "http://evil.example"})
    assert r.status_code == 200


async def test_forbidden_origin_submits_nothing(api, core):
    await api.post(
        "/api/sources/github/sweep", headers={"Origin": "http://evil.example"}
    )
    assert "SweepRequested" not in fact_types(core)


async def test_session_log_skips_partial_last_line(api, core, dev_state):
    session_dir, session_id = session_dir_of(core, dev_state)
    session_dir.mkdir(parents=True)
    done = {
        "type": "message_end",
        "message": {"role": "assistant", "content": [{"type": "text", "text": "Hi"}]},
    }
    (session_dir / "events.jsonl").write_text(json.dumps(done) + '\n{"type": "mess')
    r = await api.get(f"/api/sessions/{session_id}/log")
    assert r.status_code == 200
    assert r.json() == [{"kind": "text", "text": "Hi", "tool": None}]


@pytest.mark.parametrize(
    ("host", "status"),
    [
        ("127.0.0.1:8765", 200),
        ("localhost:8765", 200),
        ("evil.example:8765", 403),
        ("evil.example", 403),
        ("127.0.0.1:9999", 403),
        ("127.0.0.1", 403),
        ("localhost.evil.example:8765", 403),
    ],
)
async def test_host_header_must_be_local(api, host, status):
    r = await api.get("/api/apps", headers={"Host": host})
    assert r.status_code == status


async def test_foreign_host_post_submits_nothing(api, core):
    r = await api.post("/api/sources/github/sweep", headers={"Host": "evil.example"})
    assert r.status_code == 403
    assert "SweepRequested" not in fact_types(core)


@pytest.mark.parametrize("host", ["evil.example:8765", "127.0.0.1:9999"])
def test_ws_rejects_a_foreign_host(core, host):
    with (
        TestClient(core.app, base_url=BASE_URL) as client,
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect(WS_URL, headers={"Host": host}),
    ):
        pass
    assert refused.value.code == 1008


@pytest.mark.parametrize(
    ("origin", "accepted"),
    [
        ("http://evil.example", False),
        ("null", False),
        ("http://localhost:9999", False),
        ("http://127.0.0.1:8765", True),
        ("http://localhost:8765", True),
    ],
)
def test_ws_origin_check(core, origin, accepted):
    with TestClient(core.app, base_url=BASE_URL) as client:
        if accepted:
            with client.websocket_connect(WS_URL, headers={"Origin": origin}) as ws:
                assert ws.receive_json() == HELLO
        else:
            with (
                pytest.raises(WebSocketDisconnect) as refused,
                client.websocket_connect(WS_URL, headers={"Origin": origin}),
            ):
                pass
            assert refused.value.code == 1008


async def test_projectless_task_is_listed_and_shown(tmp_path):
    runtime = tmp_path / "runtime"
    core = build_core(Config(runtime_dir=runtime, apps_dir=FIXTURE_APPS))
    with core.services.transaction() as db:
        task_id = create_projectless_task(db, core.services.router)
        step_id = start_step(db, core.services.router, None, task_id, kind="work")
    transport = httpx.ASGITransport(app=core.app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client:
        listed = (await client.get("/api/tasks")).json()
        detail = (await client.get(f"/api/tasks/{task_id}")).json()
    assert [(t["id"], t["project_id"], t["position"]) for t in listed] == [
        (task_id, None, None)
    ]
    assert detail["project_id"] is None
    assert [(s["id"], s["project_id"]) for s in detail["steps"]] == [(step_id, None)]
    core.services.engine.dispose()


async def test_revise_project(api, dev_state):
    project_id = dev_state["project_id"]
    r = await api.post(
        f"/api/projects/{project_id}/revise", json={"title": "Renamed", "goal": "New"}
    )
    assert r.status_code == 200
    assert (r.json()["title"], r.json()["goal"]) == ("Renamed", "New")
    shown = (await api.get(f"/api/projects/{project_id}")).json()
    assert (shown["title"], shown["goal"]) == ("Renamed", "New")


async def test_revise_project_keeps_a_missing_field(api, dev_state):
    project_id = dev_state["project_id"]
    before = (await api.get(f"/api/projects/{project_id}")).json()
    r = await api.post(f"/api/projects/{project_id}/revise", json={"goal": "Only"})
    assert (r.json()["title"], r.json()["goal"]) == (before["title"], "Only")


async def test_revise_project_rejections(api, dev_state):
    project_id = dev_state["project_id"]
    assert (
        await api.post("/api/projects/9999/revise", json={"title": "t"})
    ).status_code == 404
    empty = await api.post(f"/api/projects/{project_id}/revise", json={"title": " "})
    assert empty.status_code == 422
    assert "title" in empty.json()["detail"]
    await api.post(f"/api/projects/{project_id}/abandon", json={})
    done = await api.post(f"/api/projects/{project_id}/revise", json={"title": "t"})
    assert done.status_code == 422


async def test_rank_project_reorders_the_list(api, core):
    with core.services.transaction() as db:
        a, b, c = (create_project(db, core.services.router, slug=s) for s in "abc")
    r = await api.post(f"/api/projects/{c}/rank", json={"rank": 1})
    assert (r.status_code, r.json()["rank"]) == (200, 1)
    listed = (await api.get("/api/projects")).json()
    assert [(p["id"], p["rank"]) for p in listed] == [(c, 1), (a, 2), (b, 3)]


async def test_projects_lists_finished_ones_last_by_activity(api, core):
    with core.services.transaction() as db:
        a, b, c = (create_project(db, core.services.router, slug=s) for s in "abc")
        for project_id in (b, a):
            core.services.router.submit(
                db, ProjectCompleteRequested(project_id=project_id), MANAGER
            )
    listed = (await api.get("/api/projects")).json()
    assert [(p["id"], p["rank"]) for p in listed] == [(c, 1), (a, None), (b, None)]


async def test_pause_and_unpause_a_project(api, dev_state):
    url = f"/api/projects/{dev_state['project_id']}"
    assert (await api.get(url)).json()["paused"] is False
    paused = await api.post(f"{url}/pause")
    assert (paused.status_code, paused.json()["paused"]) == (200, True)
    unpaused = await api.post(f"{url}/unpause")
    assert (unpaused.status_code, unpaused.json()["paused"]) == (200, False)


@pytest.mark.parametrize("change", ["pause", "unpause"])
async def test_pause_and_unpause_rejections(api, dev_state, change):
    assert (await api.post(f"/api/projects/9999/{change}")).status_code == 404
    url = f"/api/projects/{dev_state['project_id']}"
    await api.post(f"{url}/abandon", json={})
    assert (await api.post(f"{url}/{change}")).status_code == 422


async def test_rank_project_rejections(api, dev_state):
    url = f"/api/projects/{dev_state['project_id']}/rank"
    assert (
        await api.post("/api/projects/9999/rank", json={"rank": 1})
    ).status_code == (404)
    assert (await api.post(url, json={"rank": 0})).status_code == 422
    await api.post(f"/api/projects/{dev_state['project_id']}/abandon", json={})
    refused = await api.post(url, json={"rank": 1})
    assert refused.status_code == 422
    assert "not active" in refused.json()["detail"]


async def test_revise_a_done_project_keeps_it_done(api, core):
    with core.services.transaction() as db:
        project_id = create_project(db, core.services.router)
        core.services.router.submit(
            db, ProjectCompleteRequested(project_id=project_id), MANAGER
        )
    r = await api.post(
        f"/api/projects/{project_id}/revise", json={"title": "Late", "goal": "Fix"}
    )
    assert r.status_code == 200
    assert (r.json()["state"], r.json()["title"]) == ("done", "Late")


async def test_create_task_on_a_done_project_reopens_it(api, core):
    with core.services.transaction() as db:
        project_id = create_project(db, core.services.router)
        core.services.router.submit(
            db, ProjectCompleteRequested(project_id=project_id), MANAGER
        )
    r = await api.post(
        "/api/tasks",
        json={
            "app": "development",
            "task_type": "build",
            "title": "Late",
            "description": "Now.",
            "project_id": project_id,
        },
    )
    assert r.status_code == 200
    assert (await api.get(f"/api/projects/{project_id}")).json()["state"] == "active"


async def test_owner_cannot_create_a_development_task_with_no_project(api, core):
    r = await api.post(
        "/api/tasks",
        json={
            "app": "development",
            "task_type": "build",
            "title": "Fix it",
            "description": "Now.",
        },
    )
    assert r.status_code == 400
    assert "Project" in r.json()["detail"]
    assert (await api.get("/api/tasks")).json() == []
    assert "TaskCreated" not in fact_types(core)


async def test_owner_creates_a_task_in_a_project_before_its_closing_task(api, core):
    with core.services.transaction() as db:
        project_id = create_project(db, core.services.router)
    r = await api.post(
        "/api/tasks",
        json={
            "app": "development",
            "task_type": "build",
            "title": "Fix it",
            "description": "Now.",
            "project_id": project_id,
        },
    )
    assert r.status_code == 200
    assert (r.json()["title"], r.json()["project_id"]) == ("Fix it", project_id)
    tasks = (await api.get(f"/api/projects/{project_id}")).json()["tasks"]
    assert [(t["title"], t["position"]) for t in tasks] == [
        ("Fix it", 1),
        ("Project review: refactor and pitfalls", 2),
    ]


async def test_create_task_refuses_a_project_that_is_not_active(api, core):
    with core.services.transaction() as db:
        project_id = create_project(db, core.services.router)
    await api.post(f"/api/projects/{project_id}/abandon", json={})
    before = fact_types(core)
    for body in (
        {"app": "development", "project_id": project_id},
        {"app": "development", "project_id": 9999},
    ):
        r = await api.post(
            "/api/tasks", json={"task_type": "build", "title": "T", **body}
        )
        assert r.status_code == 400
        assert "active or done development Project" in r.json()["detail"]
    assert fact_types(core) == before


@pytest.mark.parametrize(
    "body",
    [
        {"app": "nowhere", "task_type": "build", "title": "T"},
        {"app": "development", "task_type": "chore", "title": "T"},
        {"app": "noticeboard", "task_type": "build", "title": "T"},
        {"app": "development", "task_type": "build", "title": "  "},
    ],
)
async def test_create_task_refuses_bad_input(api, core, body):
    r = await api.post("/api/tasks", json=body)
    assert r.status_code == 400
    assert "TaskCreateRequested" not in fact_types(core)


# Working documents


def store_document(core, project_id, text, kind="project_design", task_id=None):
    with core.services.transaction() as db:
        documents.store(
            db,
            principal="manager:development",
            project_id=project_id,
            kind=kind,
            text=text,
            source="import",
            task_id=task_id,
        )


async def test_documents_are_listed_and_read_as_markdown(core, api):
    with core.services.transaction() as db:
        db.query(AutonomyRow).filter_by(
            app="development", gate="change_project_plan"
        ).one().level = "act_silently"
        project_id = create_project(db, core.services.router)
        (task_id,) = add_tasks(db, core.services.router, project_id, "One")
    store_document(core, project_id, "# Design\n")
    store_document(core, project_id, "# Plan\n", "task_plan", task_id)

    listed = (await api.get(f"/api/projects/{project_id}/documents")).json()
    assert [(d["task_id"], d["kind"], d["version"], d["state"]) for d in listed] == [
        (None, "project_design", 1, "accepted"),
        (task_id, "task_plan", 1, "accepted"),
    ]
    read = await api.get(f"/api/projects/{project_id}/documents/{listed[1]['id']}")
    assert read.status_code == 200
    assert read.headers["content-type"].startswith("text/markdown")
    assert read.text == "# Plan\n"


async def test_a_document_of_another_project_is_not_found(core, api):
    with core.services.transaction() as db:
        first = create_project(db, core.services.router, slug="first")
        second = create_project(db, core.services.router, slug="second")
    store_document(core, first, "secret")
    (doc,) = (await api.get(f"/api/projects/{first}/documents")).json()

    assert (
        await api.get(f"/api/projects/{second}/documents/{doc['id']}")
    ).status_code == 404
    assert (await api.get(f"/api/projects/{first}/documents/9999")).status_code == 404
    assert (await api.get("/api/projects/9999/documents")).status_code == 404
    assert (await api.get("/api/projects/9999/documents/1")).status_code == 404


async def test_an_app_without_a_document_source_answers_404(core, api, monkeypatch):
    class Bare:
        """A runtime that keeps no documents."""

    with core.services.transaction() as db:
        project_id = create_project(db, core.services.router)
    installed = core.services.apps["development"]
    monkeypatch.setitem(
        core.services.apps, "development", replace(installed, runtime=Bare())
    )
    for path in ("documents", "documents/1"):
        response = await api.get(f"/api/projects/{project_id}/{path}")
        assert response.status_code == 404


async def test_health_reports_the_limit_and_queued_steps(api, core, dev_state):
    core.services.config.max_sessions = 1
    with core.services.transaction() as db:
        project_id = create_project(db, core.services.router, slug="other")
        step_id = start_step(db, core.services.router, project_id)

    health = (await api.get("/api/health")).json()

    assert health["max_sessions"] == 1
    assert health["queued"] == [
        {
            "step_id": step_id,
            "app": "development",
            "kind": "plan",
            "project_id": project_id,
            "task_id": None,
            "owner_initiated": False,
        }
    ]


# Repository


async def test_repository_names_the_core_repo_and_ref(api):
    read = await api.get("/api/repository")
    assert read.json() == {"url": "https://github.com/robbie-sp/robot", "ref": "main"}


async def test_repository_follows_the_config(tmp_path):
    config = Config(
        runtime_dir=tmp_path / "runtime",
        apps_dir=FIXTURE_APPS,
        core_repo="a/b",
        core_ref="x",
    )
    core = build_core(config)
    transport = httpx.ASGITransport(app=core.app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client:
        read = await client.get("/api/repository")
    core.services.engine.dispose()
    assert read.json() == {"url": "https://github.com/a/b", "ref": "x"}


@pytest.fixture
def interloper(core):
    found = Interloper(core.services.engine)
    yield found
    found.dispose()


async def test_an_owner_route_holds_the_write_lock_from_its_first_check(
    api, core, interloper, monkeypatch
):
    policy = core.services.router._policy
    monkeypatch.setattr(policy, "decide", interloper.wrap(policy.decide))
    note_id = manager_note(core, "ack")
    interloper.reset()  # the setup's own submit tripped the wrapper

    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "ack"})

    assert r.status_code == 200
    assert interloper.landed is False


async def test_answering_a_note_sees_one_state_after_the_request_is_logged(
    api, core, interloper, monkeypatch
):
    """Not a race: the handler's read of the Note runs after the first write."""
    note_id = manager_note(core, "ack")
    monkeypatch.setattr(handlers, "_open_note", interloper.wrap(handlers._open_note))

    r = await api.post(f"/api/notes/{note_id}/answer", json={"response": "ack"})

    assert r.status_code == 200
    assert interloper.landed is False


async def test_the_sweep_route_holds_no_write_lock_while_readers_read(api, core):
    probes = []

    class Probing(StubReader):
        def read(self, db, services):
            found = Interloper(services.engine)
            found.try_write()
            found.dispose()
            probes.append(found.landed)
            return super().read(db, services)

    dev = core.services.apps["development"]
    core.services.apps["development"] = SimpleNamespace(
        runtime=SimpleNamespace(readers=[Probing([])]), manifest=dev.manifest
    )

    r = await api.post("/api/sources/github/sweep")

    assert r.status_code == 200
    assert probes == [True]


async def test_a_note_about_a_task_returns_its_envelope(api, core, dev_state):
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind="info",
                title="For task",
                body_md="x",
                why="because",
                task_id=dev_state["task_id"],
                project_id=dev_state["project_id"],
                responses=[NoteResponse(id="ack", label="Ack")],
            ),
            MANAGER,
        )
        note_id = db.scalars(select(NoteRow.id).order_by(NoteRow.id.desc())).first()

    body = (await api.get(f"/api/notes/{note_id}")).json()

    assert body["why"] == "because"
    assert body["envelope"]["task"]["name"] == f"One (#{dev_state['task_id']})"
    assert body["envelope"]["stage"] == "plan"
