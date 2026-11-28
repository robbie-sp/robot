import pytest
from sqlalchemy import select

from core.config import Config
from core.db import transaction
from core.history import FactContext, FactRow
from core.inbox import (
    InvalidNoteResponse,
    InvalidOwnerNote,
    NoteAnswerRequested,
    NoteClearRequested,
    NoteNotOpen,
    NoteRaiseRequested,
    NoteResponse,
    NoteRow,
    register,
)
from core.policy import SCOPE, ScopeDenied, seed
from core.registry import load_apps
from core.route import (
    Request,
    RequestRow,
    RequestWithdrawRequested,
    register_route,
)

MANAGER = FactContext(principal="manager:development", app="development")
OWNER = FactContext(principal="owner")

REPOS = ["robbie-sp/robot"]
FRONT_DOOR = "development"
REVIEW_RESPONSES = [
    NoteResponse(id="approve", label="Approve"),
    NoteResponse(id="request_changes", label="Request changes", takes_text=True),
]


class InboxGatedRequested(Request):
    def gate(self):
        return "merge_pr"


def active_only(active_ids):
    return lambda _db, project_id: project_id in active_ids


@pytest.fixture(autouse=True)
def calls(monkeypatch, router):
    monkeypatch.setitem(SCOPE, "InboxGatedRequested", frozenset({"manager:*"}))
    handled = []
    router.register(
        InboxGatedRequested, lambda _db, _row, request: handled.append(request)
    )
    register_route(router)
    apps = load_apps(Config(apps={FRONT_DOOR: {"repos": REPOS}}))
    register(router, apps, FRONT_DOOR, active_only({7}))
    return handled


def review_note(request_id=None):
    return NoteRaiseRequested(
        kind="review",
        title="PR awaiting approval",
        body_md="Looks fine.",
        responses=REVIEW_RESPONSES,
        request_id=request_id,
    )


def hold_request_with_note(db, router):
    seed(db, "development", {"merge_pr": "always_ask"})
    assert router.submit(db, InboxGatedRequested(), MANAGER) == "held"
    router.submit(db, review_note(request_id=1), MANAGER)
    return 1, 3  # Fact ids: the Request, its RequestHeld, then the Note request


def fact_types(db):
    return list(db.scalars(select(FactRow.type).order_by(FactRow.id)))


def test_manager_raises_review_note(engine, router):
    with transaction(engine) as db:
        router.submit(db, review_note(), MANAGER)
        note = db.get_one(NoteRow, 1)
        assert (note.state, note.kind, note.app, note.raised_by) == (
            "open",
            "review",
            "development",
            "manager:development",
        )
        assert note.responses[1] == {
            "id": "request_changes",
            "label": "Request changes",
            "takes_text": True,
        }
        assert fact_types(db) == [
            "NoteRaiseRequested",
            "RequestAllowed",
            "NoteRaised",
            "RequestDone",
        ]


def test_session_principal_cannot_raise(engine, router):
    with transaction(engine) as db:
        with pytest.raises(ScopeDenied):
            router.submit(db, review_note(), FactContext(principal="core:work"))
        assert fact_types(db) == []


def test_raise_links_held_request_to_note(engine, router):
    with transaction(engine) as db:
        request_id, note_id = hold_request_with_note(db, router)
        assert db.get_one(RequestRow, request_id).note_id == note_id
        assert db.get_one(NoteRow, note_id).request_id == request_id


def test_answer_approve_approves_held_request(engine, router, calls):
    with transaction(engine) as db:
        request_id, note_id = hold_request_with_note(db, router)
        router.submit(
            db, NoteAnswerRequested(note_id=note_id, response="approve"), OWNER
        )
        assert db.get_one(NoteRow, note_id).state == "answered"
        assert db.get_one(NoteRow, note_id).answer == {
            "response": "approve",
            "text": None,
        }
        assert db.get_one(RequestRow, request_id).state == "done"
        assert "RequestApproved" in fact_types(db)
    assert len(calls) == 1


def test_answer_request_changes_declines_with_text(engine, router, calls):
    with transaction(engine) as db:
        request_id, note_id = hold_request_with_note(db, router)
        router.submit(
            db,
            NoteAnswerRequested(
                note_id=note_id, response="request_changes", text="rename it"
            ),
            OWNER,
        )
        assert db.get_one(RequestRow, request_id).state == "declined"
        declined = db.scalars(
            select(FactRow).where(FactRow.type == "RequestDeclined")
        ).one()
        assert declined.payload == {
            "request_id": request_id,
            "response": "request_changes",
            "text": "rename it",
        }
    assert calls == []


def test_answer_needs_text_when_response_takes_text(engine, router):
    with transaction(engine) as db:
        _, note_id = hold_request_with_note(db, router)
        with pytest.raises(InvalidNoteResponse):
            router.submit(
                db,
                NoteAnswerRequested(note_id=note_id, response="request_changes"),
                OWNER,
            )


def test_answer_rejects_text_when_response_takes_none(engine, router):
    with transaction(engine) as db:
        _, note_id = hold_request_with_note(db, router)
        with pytest.raises(InvalidNoteResponse):
            router.submit(
                db,
                NoteAnswerRequested(note_id=note_id, response="approve", text="x"),
                OWNER,
            )


def test_answer_unknown_response_rejected(engine, router):
    with transaction(engine) as db:
        _, note_id = hold_request_with_note(db, router)
        with pytest.raises(InvalidNoteResponse):
            router.submit(
                db, NoteAnswerRequested(note_id=note_id, response="maybe"), OWNER
            )


def test_answer_without_request_only_answers(engine, router):
    with transaction(engine) as db:
        router.submit(db, review_note(), MANAGER)
        router.submit(db, NoteAnswerRequested(note_id=1, response="approve"), OWNER)
        assert db.get_one(NoteRow, 1).state == "answered"
        assert "RequestApproved" not in fact_types(db)


def test_answer_cleared_note_rejected(engine, router):
    with transaction(engine) as db:
        request_id, note_id = hold_request_with_note(db, router)
        router.submit(
            db, RequestWithdrawRequested(request_id=request_id, reason="stale"), MANAGER
        )
        router.submit(
            db,
            NoteClearRequested(note_id=note_id, reason="withdrawn", link="http://x"),
            MANAGER,
        )
        cleared = db.get_one(NoteRow, note_id)
        assert (cleared.state, cleared.link) == ("cleared", "http://x")
        with pytest.raises(NoteNotOpen):
            router.submit(
                db, NoteAnswerRequested(note_id=note_id, response="approve"), OWNER
            )
        assert db.get_one(RequestRow, request_id).state == "withdrawn"


def test_clear_answered_note_rejected(engine, router):
    with transaction(engine) as db:
        router.submit(db, review_note(), MANAGER)
        router.submit(db, NoteAnswerRequested(note_id=1, response="approve"), OWNER)
        with pytest.raises(NoteNotOpen):
            router.submit(db, NoteClearRequested(note_id=1, reason="late"), MANAGER)


def owner_note(**target):
    return NoteRaiseRequested(kind=None, title="Idea", body_md="Do a thing", **target)


def test_owner_note_routed_to_front_door(engine, router):
    with transaction(engine) as db:
        router.submit(db, owner_note(target_repo="robbie-sp/robot"), OWNER)
        note = db.get_one(NoteRow, 1)
        assert (note.app, note.kind, note.state, note.raised_by) == (
            FRONT_DOOR,
            None,
            "open",
            "owner",
        )
        assert note.target_repo == "robbie-sp/robot"
        router.submit(db, owner_note(target_project_id=7), OWNER)
        assert db.get_one(NoteRow, 5).target_project_id == 7


def test_owner_note_inactive_project_rejected(engine, router):
    with transaction(engine) as db, pytest.raises(InvalidOwnerNote):
        router.submit(db, owner_note(target_project_id=8), OWNER)


def test_owner_note_unknown_repo_rejected(engine, router):
    with transaction(engine) as db, pytest.raises(InvalidOwnerNote):
        router.submit(db, owner_note(target_repo="someone/else"), OWNER)


def test_owner_note_needs_exactly_one_target(engine, router):
    with transaction(engine) as db:
        with pytest.raises(InvalidOwnerNote):
            router.submit(db, owner_note(), OWNER)
        with pytest.raises(InvalidOwnerNote):
            router.submit(
                db,
                owner_note(target_repo="robbie-sp/robot", target_project_id=7),
                OWNER,
            )


def test_register_completes_inbox_scope(router):
    with pytest.raises(ValueError, match="ProjectCreateRequested") as caught:
        # the inbox handlers are registered; only other components are missing
        router.assert_complete()
    assert "NoteRaiseRequested" not in str(caught.value)
    assert "NoteClearRequested" not in str(caught.value)
