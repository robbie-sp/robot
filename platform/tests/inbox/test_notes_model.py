import pytest

from core.inbox import NoteRaised, NoteRaiseRequested


def raised(**fields):
    base = {
        "note_id": 1,
        "raised_by": "manager:development",
        "app": "development",
        "kind": "info",
        "title": "t",
        "body_md": "b",
        "responses": [],
        "priority": "normal",
        "provenance": {},
        "project_id": None,
        "task_id": None,
        "request_id": None,
        "subject": {},
        "target_project_id": None,
    }
    return NoteRaised.model_validate(base | fields)


@pytest.mark.parametrize(
    ("old", "new"),
    [("steer", "question"), ("authorise", "decide"), ("do", "info"), (None, None)],
)
def test_a_replayed_fact_with_an_old_kind_reads_as_a_template(old, new):
    assert raised(kind=old).kind == new


def test_a_fact_without_the_new_fields_validates():
    note = raised()
    assert (note.why, note.exact_action, note.envelope) == (None, None, None)


def test_a_request_with_an_old_kind_reads_as_a_template():
    request = NoteRaiseRequested.model_validate(
        {"kind": "steer", "title": "t", "body_md": "b"}
    )
    assert request.kind == "question"


def test_a_requester_cannot_write_the_envelope():
    assert "envelope" not in NoteRaiseRequested.model_fields
    request = NoteRaiseRequested.model_validate(
        {"kind": "info", "title": "t", "body_md": "b", "envelope": {"stages": ["x"]}}
    )
    assert not hasattr(request, "envelope")
