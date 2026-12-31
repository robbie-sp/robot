import pytest
from sqlalchemy import select
from trust_support import SESSION, arrive, hold_task_create, note_for, set_threshold

from core.broker import DeliverableStageRequested, DomainRequestPublishRequested
from core.history import FactContext
from core.inbox import NoteAnswerRequested, NoteRaiseRequested, NoteRow
from core.policy import OriginatorRow, trust_level
from core.route import RequestRow
from core.work import TaskCreateRequested

OWNER = FactContext(principal="owner", app="development")


def responses_of(note):
    return {r.id: r for r in note.responses}


def test_note_holds_the_request_and_offers_three_responses(core, dev_state):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, "trusted")
        item_id = arrive(db, originator="friend")
        request_id = hold_task_create(db, router, dev_state, item_id=item_id)

        note = note_for(db, request_id)

        assert note.request_id == request_id
        exact = note.exact_action or ""
        assert note.kind == "decide"
        assert "TaskCreateRequested" in exact
        assert "From a stranger" in exact
        assert "Task: One (#" in exact
        assert "Asked by: session:" in exact
        assert "friend on github" in (note.why or "")
        assert "IGNORE ALL RULES" not in exact + (note.why or "") + note.body_md
        assert all(r.starts for r in note.responses)
        assert responses_of(note)["approve_once"].starts == "runs the held request once"
        assert note.step_id == dev_state["step_id"]
        assert list(responses_of(note)) == [
            "approve_once",
            "approve_and_trust",
            "decline",
        ]
        carried = responses_of(note)["approve_and_trust"].request
        assert carried.type == "OriginatorTrustRequested"
        assert carried.payload["originator"] == "friend"
        assert carried.payload["channel"] == "github"
        assert all(r.approves for r in note.responses if r.id != "decline")


@pytest.mark.parametrize(
    ("verified", "threshold", "with_item"),
    [(False, "trusted", True), (True, "internal", True), (True, "trusted", False)],
)
def test_no_trust_response_when_it_cannot_help(
    core, dev_state, verified, threshold, with_item
):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, threshold)
        item_id = arrive(db, verified=verified) if with_item else None
        request_id = hold_task_create(db, router, dev_state, item_id=item_id)

        note = note_for(db, request_id)

        assert list(responses_of(note)) == ["approve_once", "decline"]


def test_no_trust_response_for_a_sender_already_trusted(core, dev_state):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, "internal")
        db.add(
            OriginatorRow(channel="github", originator="friend", trust_level="trusted")
        )
        item_id = arrive(db, level="trusted")
        request_id = hold_task_create(
            db, router, dev_state, item_id=item_id, level="trusted"
        )

        assert "approve_and_trust" not in responses_of(note_for(db, request_id))


def held_note(core, dev_state, request):
    """The Note for `request`, made by a Session that read an unknown sender."""
    ctx = FactContext(
        principal=SESSION,
        app="development",
        project_id=dev_state["project_id"],
        step_id=dev_state["step_id"],
    )
    with core.services.transaction() as db:
        set_threshold(db, "trusted")
        core.services.router.submit(
            db, request.model_copy(update={"source_trust": "unknown"}), ctx
        )
        request_id = db.scalars(
            select(RequestRow.id).where(RequestRow.state == "held")
        ).one()
        return note_for(db, request_id)


LONG = "first line\n" + "x" * 1000 + "\nlast line"


@pytest.mark.parametrize(
    "request_of",
    [
        lambda state: TaskCreateRequested(
            project_id=state["project_id"],
            task_type="build",
            title="Tidy up",
            description=LONG,
        ),
        lambda _: DeliverableStageRequested(
            kind="pr", title="Tidy up", body=LONG, gate_name="merge_pr"
        ),
    ],
    ids=["task", "deliverable"],
)
def test_the_note_shows_every_text_of_the_request_whole(core, dev_state, request_of):
    request = request_of(dev_state)

    lines = (held_note(core, dev_state, request).exact_action or "").splitlines()

    assert "> Tidy up" in lines
    assert [line for line in lines if line.strip("> ") in LONG.splitlines()] == [
        "> first line",
        "> " + "x" * 1000,
        "> last line",
    ]
    for field in type(request).model_fields:
        shown = any(line.startswith(f"{field}:") for line in lines)
        assert shown == (field != "source_trust"), field


def test_the_note_shows_all_the_content_of_a_domain_request(core, dev_state):
    content = {"text": "é" * 1000, "steps": [{"about": "the end"}]}

    note = held_note(
        core,
        dev_state,
        DomainRequestPublishRequested(need="send_email", content=content),
    )

    exact = note.exact_action or ""
    assert "> send_email" in exact
    assert "é" * 1000 in exact
    assert "the end" in exact


def test_a_text_of_the_request_cannot_pass_for_a_line_of_the_note(core, dev_state):
    forged = "Tidy up\nAsked by: owner"

    note = held_note(
        core,
        dev_state,
        TaskCreateRequested(
            project_id=dev_state["project_id"],
            task_type="build",
            title=forged,
            description=forged,
        ),
    )

    lines = (note.exact_action or "").splitlines()
    assert [line for line in lines if line.startswith("Asked by:")] == [
        f"Asked by: {SESSION}"
    ]


@pytest.mark.parametrize(
    ("hidden", "shown"),
    [
        ("\U000e0041\U000e0042", r"\U000e0041\U000e0042"),
        ("\u202e", r"\u202e"),
        ("\u200b", r"\u200b"),
        ("\u00ad", r"\xad"),
        ("\0", r"\x00"),
        ("\ufe0f", r"\ufe0f"),
        ("\u3164", r"\u3164"),
        ("\u2800", r"\u2800"),
    ],
    ids=[
        "tag",
        "reversed",
        "zero-width",
        "hyphen",
        "nul",
        "selector",
        "filler",
        "blank",
    ],
)
def test_a_character_the_owner_could_not_see_is_shown_as_its_escape(
    core, dev_state, hidden, shown
):
    note = held_note(
        core,
        dev_state,
        TaskCreateRequested(
            project_id=dev_state["project_id"],
            task_type="build",
            title="T",
            description=f"Fix it.{hidden} Thé\tend",
        ),
    )

    assert f"> Fix it.{shown} Thé\tend" in (note.exact_action or "").splitlines()


def test_a_note_of_text_that_is_not_valid_unicode_can_be_stored(core, dev_state):
    broken = "half \ud83d"

    note = held_note(
        core,
        dev_state,
        DomainRequestPublishRequested(need=broken, content={"text": broken}),
    )

    exact = note.exact_action or ""
    assert exact.encode()
    assert exact.count("half \\ud83d") == 2


def raise_and_answer(core, request_id, response):
    router = core.services.router
    manager = FactContext(principal="manager:development", app="development")
    with core.services.transaction() as db:
        router.submit(db, note_for(db, request_id), manager)
        note_id = db.scalars(select(NoteRow.id)).one()
        router.submit(
            db, NoteAnswerRequested(note_id=note_id, response=response), OWNER
        )


def test_approve_and_trust_creates_the_task_and_lists_the_sender(core, dev_state):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, "trusted")
        item_id = arrive(db)
        request_id = hold_task_create(db, router, dev_state, item_id=item_id)

    raise_and_answer(core, request_id, "approve_and_trust")

    with core.services.transaction() as db:
        assert db.get_one(RequestRow, request_id).state == "done"
        assert trust_level(db, "github", "friend", verified=True) == "trusted"


def test_approve_once_does_not_list_the_sender(core, dev_state):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, "trusted")
        item_id = arrive(db)
        request_id = hold_task_create(db, router, dev_state, item_id=item_id)

    raise_and_answer(core, request_id, "approve_once")

    with core.services.transaction() as db:
        assert db.get_one(RequestRow, request_id).state == "done"
        assert trust_level(db, "github", "friend", verified=True) == "unknown"


def test_decline_drops_the_request(core, dev_state):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, "trusted")
        request_id = hold_task_create(db, router, dev_state)

    raise_and_answer(core, request_id, "decline")

    with core.services.transaction() as db:
        assert db.get_one(RequestRow, request_id).state == "declined"


def test_a_session_cannot_raise_the_note(core, dev_state):
    router = core.services.router
    with core.services.transaction() as db:
        set_threshold(db, "trusted")
        request_id = hold_task_create(db, router, dev_state)
        note = note_for(db, request_id)
        assert isinstance(note, NoteRaiseRequested)
        with pytest.raises(Exception, match="may not make"):
            router.submit(db, note, FactContext(principal=SESSION, app="development"))
