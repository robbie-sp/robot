import pytest
from pydantic import ValidationError
from sqlalchemy import select
from work_support import create_bare_project

from core.client.facts import CoreRestartFailed
from core.config import Config
from core.history import FactContext, FactRow, SubscriberRunner, append, payload_of
from core.inbox import (
    InvalidOwnerNote,
    NoteForwarded,
    NoteRaised,
    NoteRaiseRequested,
    NoteRow,
)
from core.preflight import preflight
from core.registry import NoteField
from core.wiring import build_core, build_services
from noticeboard.app import NoticeboardConfig

REPO = "robbie-sp/robot"
OWNER = FactContext(principal="owner")


class Board:
    """Drives the noticeboard Manager over a real Core."""

    def __init__(self, services):
        self.services = services
        installed = services.apps["noticeboard"]
        self.manager = installed.runtime.manager(services, installed.manifest)
        self.runner = SubscriberRunner(services.engine, services.bus, [self.manager])

    def drive(self):
        while self.runner.catch_up(self.manager):
            pass

    def raise_owner_note(self, **fields):
        with self.services.transaction() as db:
            self.services.router.submit(
                db,
                NoteRaiseRequested(
                    kind=None, title="Idea", body_md="Do a thing", **fields
                ),
                OWNER,
            )

    def facts(self, *types):
        with self.services.transaction() as db:
            rows = db.scalars(
                select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
            )
            return [payload_of(row) for row in rows]

    def notes(self):
        with self.services.transaction() as db:
            return list(db.scalars(select(NoteRow).order_by(NoteRow.id)))


@pytest.fixture
def board(tmp_path, fake_github):
    runtime = tmp_path / "runtime"
    config = Config(
        runtime_dir=runtime,
        apps={"development": {"repos": [REPO]}},
        checkout_dir=tmp_path / "checkout",
    )
    services = build_services(config, github=fake_github.tool(runtime))
    yield Board(services)
    services.engine.dispose()


def test_noticeboard_is_the_front_door(board):
    assert board.services.front_door == "noticeboard"


def test_owner_note_is_forwarded_to_route_to(board):
    board.raise_owner_note(subject={"repo": REPO})
    (raised,) = board.facts("NoteRaised")
    assert isinstance(raised, NoteRaised)
    assert raised.app == "noticeboard"

    board.drive()

    (forwarded,) = board.facts("NoteForwarded")
    assert isinstance(forwarded, NoteForwarded)
    assert (forwarded.note_id, forwarded.from_app, forwarded.to_app) == (
        raised.note_id,
        "noticeboard",
        "development",
    )
    (note,) = board.notes()
    assert (note.id, note.app, note.state) == (raised.note_id, "development", "open")
    with board.services.transaction() as db:
        (request,) = db.scalars(
            select(FactRow).where(FactRow.type == "NoteForwardRequested")
        )
    assert request.principal == "manager:noticeboard"
    assert request.app == "noticeboard"


def test_note_about_a_project_is_not_forwarded(board):
    with board.services.transaction() as db:
        project_id = create_bare_project(db, board.services.router, repo=REPO)
    board.raise_owner_note(target_project_id=project_id)

    board.drive()

    assert board.facts("NoteForwarded") == []
    (note,) = board.notes()
    assert note.app == "development"


def test_core_restart_failed_raises_info_note(board):
    with board.services.transaction() as db:
        append(
            db,
            CoreRestartFailed(error="CalledProcessError: npm ci failed"),
            FactContext(principal="core:client"),
        )

    board.drive()

    (note,) = board.notes()
    assert (note.raised_by, note.app, note.kind) == (
        "manager:noticeboard",
        "noticeboard",
        "info",
    )
    assert note.title == "Core restart failed"
    assert "npm ci failed" in note.body_md
    assert note.priority == "low"
    assert [r["id"] for r in note.responses] == ["acknowledge"]
    assert board.facts("NoteForwarded") == []


def test_owner_note_fields_come_from_the_route_to_app(board):
    runtime = board.services.apps["noticeboard"].runtime
    assert runtime.owner_note_fields(board.services.apps) == [
        NoteField(name="repo", label="Repository", choices=[REPO])
    ]


def test_check_owner_note_is_the_route_to_apps(board):
    runtime = board.services.apps["noticeboard"].runtime
    with board.services.transaction() as db:
        runtime.check_owner_note(db, {"repo": REPO}, board.services.apps)
        with pytest.raises(InvalidOwnerNote):
            runtime.check_owner_note(db, {"repo": "x/y"}, board.services.apps)


def test_config_routes_to_development_by_default():
    assert NoticeboardConfig().route_to == "development"


def test_config_rejects_unknown_key():
    with pytest.raises(ValidationError):
        NoticeboardConfig.model_validate({"route": "development"})


@pytest.mark.parametrize("route_to", ["nowhere", "noticeboard"])
def test_core_refuses_to_build_with_a_bad_route_to(tmp_path, fake_github, route_to):
    runtime = tmp_path / "runtime"
    config = Config(
        runtime_dir=runtime,
        apps={"development": {"repos": [REPO]}, "noticeboard": {"route_to": route_to}},
    )

    with pytest.raises(ValueError, match="route_to"):
        build_core(config, github=fake_github.tool(runtime))
    with pytest.raises(ValueError, match="route_to"):
        preflight(config)
