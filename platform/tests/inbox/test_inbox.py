import pytest
from sqlalchemy import select

from core.client.requests import CoreRestartRequested
from core.config import Config
from core.db import transaction
from core.history import FactContext, FactRow
from core.inbox import (
    BareTaskNumber,
    InvalidNoteResponse,
    InvalidNoteTemplate,
    InvalidOwnerNote,
    NoteAnswerRequested,
    NoteClearRequested,
    NoteForwardRequested,
    NoteNotForwardable,
    NoteNotOpen,
    NoteRaiseRequested,
    NoteRequest,
    NoteResponse,
    NoteRow,
    register,
)
from core.inbox import handlers as inbox_handlers
from core.policy import SCOPE, ScopeDenied, seed
from core.registry import load_apps
from core.route import (
    Request,
    RequestRow,
    RequestWithdrawRequested,
    register_route,
)

MANAGER = FactContext(principal="manager:development", app="development")
NOTICEBOARD = FactContext(principal="manager:noticeboard", app="noticeboard")
OWNER = FactContext(principal="owner")

REPOS = ["robbie-sp/robot"]
FRONT_DOOR = "noticeboard"
REVIEW_RESPONSES = [
    NoteResponse(id="approve", label="Approve"),
    NoteResponse(id="request_changes", label="Request changes", takes_text=True),
]


class InboxGatedRequested(Request):
    def gate(self):
        return "merge_pr"


def active_projects(apps_by_id):
    return lambda _db, project_id: apps_by_id.get(project_id)


@pytest.fixture(autouse=True)
def calls(monkeypatch, router):
    monkeypatch.setitem(SCOPE, "InboxGatedRequested", frozenset({"manager:*"}))
    handled = []
    router.register(
        InboxGatedRequested, lambda _db, _row, request: handled.append(request)
    )
    register_route(router)
    apps = load_apps(Config(apps={"development": {"repos": REPOS}}))
    register(
        router, apps, FRONT_DOOR, active_projects({7: "development", 9: "elsewhere"})
    )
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
            "approves": False,
            "request": None,
            "starts": None,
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


def test_manager_cannot_attach_a_note_to_another_apps_held_request(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        assert router.submit(db, InboxGatedRequested(), MANAGER) == "held"
        with pytest.raises(ValueError, match="development"):
            router.submit(db, review_note(request_id=1), NOTICEBOARD)
        assert db.get_one(RequestRow, 1).note_id is None
        assert "NoteRaised" not in fact_types(db)


def test_note_cannot_attach_to_a_request_that_is_not_held(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        assert router.submit(db, InboxGatedRequested(), MANAGER) == "held"
        router.submit(
            db, RequestWithdrawRequested(request_id=1, reason="stale"), MANAGER
        )
        with pytest.raises(ValueError, match="withdrawn, not held"):
            router.submit(db, review_note(request_id=1), MANAGER)
        assert "NoteRaised" not in fact_types(db)


def test_owner_note_cannot_hold_a_request(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        assert router.submit(db, InboxGatedRequested(), MANAGER) == "held"
        with pytest.raises(InvalidOwnerNote, match="request_id"):
            router.submit(
                db,
                owner_note(subject={"repo": "robbie-sp/robot"}, request_id=1),
                OWNER,
            )
        assert db.get_one(RequestRow, 1).note_id is None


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
        router.submit(db, owner_note(subject={"repo": "robbie-sp/robot"}), OWNER)
        note = db.get_one(NoteRow, 1)
        assert (note.app, note.kind, note.state, note.raised_by) == (
            FRONT_DOOR,
            None,
            "open",
            "owner",
        )
        raised = db.scalars(select(FactRow).where(FactRow.type == "NoteRaised")).one()
        assert raised.payload["subject"] == {"repo": "robbie-sp/robot"}
        router.submit(db, owner_note(target_project_id=7), OWNER)
        assert db.get_one(NoteRow, 5).target_project_id == 7


def test_owner_note_about_project_goes_to_its_app(engine, router):
    with transaction(engine) as db:
        router.submit(db, owner_note(target_project_id=9), OWNER)
        assert db.get_one(NoteRow, 1).app == "elsewhere"


def test_project_note_goes_to_project_app(engine, router):
    with transaction(engine) as db:
        router.submit(db, owner_note(target_project_id=7), OWNER)
        assert db.get_one(NoteRow, 1).app == "development"
        assert "NoteForwarded" not in fact_types(db)


def test_owner_note_inactive_project_rejected(engine, router):
    with (
        transaction(engine) as db,
        pytest.raises(InvalidOwnerNote, match="Project 8 is abandoned or missing"),
    ):
        router.submit(db, owner_note(target_project_id=8), OWNER)


def test_owner_note_for_unconfigured_repo_rejected(engine, router):
    with pytest.raises(InvalidOwnerNote), transaction(engine) as db:
        router.submit(db, owner_note(subject={"repo": "x/y"}), OWNER)
    with transaction(engine) as db:
        assert fact_types(db) == []


def test_owner_note_needs_a_subject_or_a_project(engine, router):
    with transaction(engine) as db:
        with pytest.raises(InvalidOwnerNote):
            router.submit(db, owner_note(), OWNER)
        with pytest.raises(InvalidOwnerNote):
            router.submit(
                db,
                owner_note(subject={"repo": "robbie-sp/robot"}, target_project_id=7),
                OWNER,
            )


def restart_note():
    return NoteRaiseRequested(
        kind="decide",
        title="Restart?",
        body_md="Core changed.",
        responses=[
            NoteResponse(
                id="restart_now",
                label="Restart now",
                request=NoteRequest.of(CoreRestartRequested()),
                starts="Core restarts",
            ),
            NoteResponse(id="later", label="Later", starts="nothing"),
        ],
    )


def test_response_request_submitted_as_owner(engine, router):
    restarts = []
    router.register(
        CoreRestartRequested, lambda _db, row, _request: restarts.append(row.principal)
    )
    with transaction(engine) as db:
        router.submit(db, restart_note(), MANAGER)
        router.submit(db, restart_note(), MANAGER)
        router.submit(db, NoteAnswerRequested(note_id=5, response="later"), OWNER)
        assert restarts == []
        router.submit(db, NoteAnswerRequested(note_id=1, response="restart_now"), OWNER)
        restart = db.scalars(
            select(FactRow).where(FactRow.type == "CoreRestartRequested")
        ).one()
        assert restart.principal == "owner"
        assert db.get_one(RequestRow, restart.id).state == "done"
    assert restarts == ["owner"]


def test_note_request_of_names_the_request():
    assert NoteRequest.of(CoreRestartRequested(mode="when_idle")) == NoteRequest(
        type="CoreRestartRequested", payload={"mode": "when_idle", "source_trust": None}
    )


def note_carrying(request):
    return NoteRaiseRequested(
        kind="info",
        title="Merged",
        body_md="Done.",
        responses=[
            NoteResponse(id="acknowledge", label="Acknowledge", request=request)
        ],
    )


def test_note_carrying_unlisted_request_rejected_at_raise(engine, router):
    with transaction(engine) as db:
        request_id, note_id = hold_request_with_note(db, router)
        facts_before = fact_types(db)
    approve = NoteAnswerRequested(note_id=note_id, response="approve")
    with pytest.raises(InvalidNoteResponse), transaction(engine) as db:
        router.submit(db, note_carrying(NoteRequest.of(approve)), MANAGER)
    with transaction(engine) as db:
        assert db.get_one(RequestRow, request_id).state == "held"
        assert fact_types(db) == facts_before


def test_response_request_scope_checked(engine, router):
    with pytest.raises(InvalidNoteResponse), transaction(engine) as db:
        router.submit(
            db,
            note_carrying(NoteRequest(type="InboxGatedRequested", payload={})),
            MANAGER,
        )
    with transaction(engine) as db:
        assert fact_types(db) == []


class InboxCountedRequested(Request):
    count: int


def test_note_carrying_invalid_payload_rejected_at_raise(engine, router, monkeypatch):
    monkeypatch.setattr(
        inbox_handlers, "NOTE_CARRIED_REQUESTS", frozenset({"InboxCountedRequested"})
    )
    bad = NoteRequest(type="InboxCountedRequested", payload={"count": "many"})
    with pytest.raises(InvalidNoteResponse), transaction(engine) as db:
        router.submit(db, note_carrying(bad), MANAGER)
    with transaction(engine) as db:
        assert fact_types(db) == []


def test_register_completes_inbox_scope(router):
    with pytest.raises(ValueError, match="ProjectCreateRequested") as caught:
        # the inbox handlers are registered; only other components are missing
        router.assert_complete()
    assert "NoteRaiseRequested" not in str(caught.value)
    assert "NoteClearRequested" not in str(caught.value)
    assert "NoteForwardRequested" not in str(caught.value)


def raise_front_door_note(db, router):
    router.submit(db, owner_note(subject={"repo": "robbie-sp/robot"}), OWNER)
    return 1


def test_forward_moves_the_note_to_another_app(engine, router):
    with transaction(engine) as db:
        note_id = raise_front_door_note(db, router)
        router.submit(
            db, NoteForwardRequested(note_id=note_id, to_app="development"), NOTICEBOARD
        )
        assert db.get_one(NoteRow, note_id).app == "development"
        forwarded = db.scalars(
            select(FactRow).where(FactRow.type == "NoteForwarded")
        ).one()
        assert forwarded.payload == {
            "note_id": note_id,
            "from_app": "noticeboard",
            "to_app": "development",
        }
        assert forwarded.principal == "core:inbox"


def test_forward_rejected_unless_current_app(engine, router):
    with transaction(engine) as db:
        note_id = raise_front_door_note(db, router)
        with pytest.raises(NoteNotForwardable):
            router.submit(
                db,
                NoteForwardRequested(note_id=note_id, to_app="development"),
                MANAGER,
            )
        assert db.get_one(NoteRow, note_id).app == "noticeboard"


def test_forward_rejected_for_a_manager_note(engine, router):
    with transaction(engine) as db:
        router.submit(db, review_note(), MANAGER)
        with pytest.raises(NoteNotForwardable):
            router.submit(
                db, NoteForwardRequested(note_id=1, to_app="noticeboard"), MANAGER
            )


def test_forward_rejected_for_a_note_not_open(engine, router):
    with transaction(engine) as db:
        note_id = raise_front_door_note(db, router)
        router.submit(
            db, NoteClearRequested(note_id=note_id, reason="done"), NOTICEBOARD
        )
        with pytest.raises(NoteNotForwardable):
            router.submit(
                db,
                NoteForwardRequested(note_id=note_id, to_app="development"),
                NOTICEBOARD,
            )


def test_forward_rejected_to_an_app_not_installed(engine, router):
    with transaction(engine) as db:
        note_id = raise_front_door_note(db, router)
        with pytest.raises(NoteNotForwardable):
            router.submit(
                db, NoteForwardRequested(note_id=note_id, to_app="nowhere"), NOTICEBOARD
            )


def test_forwarded_note_can_be_cleared_by_its_new_app(engine, router):
    with transaction(engine) as db:
        note_id = raise_front_door_note(db, router)
        router.submit(
            db, NoteForwardRequested(note_id=note_id, to_app="development"), NOTICEBOARD
        )
        router.submit(
            db,
            NoteClearRequested(note_id=note_id, reason="Project created", link="#/p/1"),
            MANAGER,
        )
        note = db.get_one(NoteRow, note_id)
        assert (note.state, note.link, note.app) == ("cleared", "#/p/1", "development")


def test_owner_cannot_forward_a_note(engine, router):
    with transaction(engine) as db:
        note_id = raise_front_door_note(db, router)
        with pytest.raises(ScopeDenied):
            router.submit(
                db, NoteForwardRequested(note_id=note_id, to_app="development"), OWNER
            )


def starts(response_id, label=None, **fields):
    return NoteResponse(
        id=response_id, label=label or response_id, starts="x", **fields
    )


def raised_note(**fields):
    base = {"title": "Ready", "body_md": "b", "provenance": {}}
    return NoteRaiseRequested.model_validate(base | fields)


TEMPLATE_MISFITS = {
    "question with no text response": raised_note(
        kind="question", responses=[NoteResponse(id="ok", label="Ok")]
    ),
    "question with two text responses": raised_note(
        kind="question",
        responses=[
            NoteResponse(id="a", label="A", takes_text=True),
            NoteResponse(id="b", label="B", takes_text=True),
        ],
    ),
    "decide with one response": raised_note(kind="decide", responses=[starts("a")]),
    "decide option without starts": raised_note(
        kind="decide", responses=[starts("a"), NoteResponse(id="b", label="B")]
    ),
    "review without request_changes": raised_note(
        kind="review", responses=[NoteResponse(id="approve", label="Approve")]
    ),
    "info with no response": raised_note(kind="info", responses=[]),
    "info response that starts something": raised_note(
        kind="info", responses=[starts("a")]
    ),
}


@pytest.mark.parametrize("note", TEMPLATE_MISFITS.values(), ids=TEMPLATE_MISFITS)
def test_a_note_whose_responses_do_not_fit_its_template_is_refused(
    engine, router, note
):
    with transaction(engine) as db:
        with pytest.raises(InvalidNoteTemplate):
            router.submit(db, note, MANAGER)
        assert db.scalars(select(NoteRow)).all() == []


WHY_KINDS = {
    "question": [NoteResponse(id="a", label="A", takes_text=True)],
    "decide": [starts("a"), starts("b")],
    "review": [
        NoteResponse(id="approve", label="Approve"),
        NoteResponse(id="request_changes", label="Change", takes_text=True),
    ],
}


@pytest.mark.parametrize("why", [None, "", "  "])
@pytest.mark.parametrize("kind", WHY_KINDS)
def test_a_note_about_a_project_needs_a_why(engine, router, kind, why):
    note = raised_note(kind=kind, responses=WHY_KINDS[kind], project_id=1, why=why)
    with transaction(engine) as db, pytest.raises(InvalidNoteTemplate, match="why"):
        router.submit(db, note, MANAGER)


def test_a_note_without_a_project_or_task_and_an_info_need_no_why(engine, router):
    bare = raised_note(kind="decide", responses=WHY_KINDS["decide"])
    info = raised_note(kind="info", responses=[NoteResponse(id="ok", label="Ok")])
    with transaction(engine) as db:
        router.submit(db, bare, MANAGER)
        router.submit(db, info.model_copy(update={"project_id": 1}), MANAGER)


def test_a_decide_holding_a_request_needs_an_exact_action(engine, router):
    decide = raised_note(
        kind="decide", responses=[starts("a"), starts("b")], request_id=1
    )
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        router.submit(db, InboxGatedRequested(), MANAGER)
        with pytest.raises(InvalidNoteTemplate, match="exact_action"):
            router.submit(db, decide, MANAGER)
        router.submit(db, decide.model_copy(update={"exact_action": "Run it"}), MANAGER)
        assert db.scalars(select(NoteRow)).one().exact_action == "Run it"


PASSING = {
    "info": {"kind": "info", "responses": [NoteResponse(id="ok", label="Ok")]},
    "question": {
        "kind": "question",
        "responses": [NoteResponse(id="a", label="A", takes_text=True)],
    },
    "decide": {"kind": "decide", "responses": [starts("a"), starts("b")]},
    "review": {"kind": "review", "responses": REVIEW_RESPONSES},
}


@pytest.mark.parametrize("fields", PASSING.values(), ids=PASSING)
def test_a_note_that_fits_its_template_is_raised(engine, router, fields):
    with transaction(engine) as db:
        router.submit(db, raised_note(**fields), MANAGER)
        assert db.get_one(NoteRow, 1).kind == fields["kind"]


@pytest.mark.parametrize("field", ["title", "why", "exact_action", "label", "starts"])
def test_a_bare_task_number_in_manager_wording_refuses_the_note(engine, router, field):
    fields = {"title": "Ready", "why": "why", "exact_action": "act"}
    label, starts_text = "Ok", "runs it"
    if field == "label":
        label = "Open Task 5"
    elif field == "starts":
        starts_text = "Task 5 reruns"
    else:
        fields[field] = "Task 5 is ready"
    note = raised_note(
        kind="decide",
        responses=[
            NoteResponse(id="ok", label=label, starts=starts_text),
            starts("b"),
        ],
        **fields,
    )
    with transaction(engine) as db:
        with pytest.raises(BareTaskNumber, match="Task 5"):
            router.submit(db, note, MANAGER)
        assert db.scalars(select(NoteRow)).all() == []


def test_a_task_number_in_the_body_is_accepted(engine, router):
    with transaction(engine) as db:
        router.submit(
            db,
            raised_note(
                kind="info",
                body_md="The design says Task 3 comes first.",
                responses=[NoteResponse(id="ok", label="Ok")],
            ),
            MANAGER,
        )
        assert db.get_one(NoteRow, 1).body_md.startswith("The design")


def test_a_note_names_the_field_in_a_refusal(engine, router):
    note = raised_note(
        kind="info",
        title="Task 5 is ready",
        responses=[NoteResponse(id="a", label="A")],
    )
    with transaction(engine) as db, pytest.raises(BareTaskNumber) as error:
        router.submit(db, note, MANAGER)
    assert "title" in str(error.value)
