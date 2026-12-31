import pytest
from sqlalchemy import select
from work_support import MANAGER

from core.history import FactRow, payload_of
from core.inbox import (
    BareTaskNumber,
    NoteLink,
    NoteRaised,
    NoteRaiseRequested,
    NoteResponse,
    NoteRow,
)
from core.work import ProjectRow, StepRow, TaskRow


def raise_note(core, title="Ready", **fields):
    note = NoteRaiseRequested(
        kind="info",
        title=title,
        body_md="b",
        responses=[NoteResponse(id="ok", label="Ok")],
        **fields,
    )
    with core.services.transaction() as db:
        core.services.router.submit(db, note, MANAGER)
        return db.scalars(select(NoteRow).order_by(NoteRow.id.desc())).first()


def test_a_task_note_carries_the_header(core, dev_state):
    with core.services.transaction() as db:
        db.get_one(TaskRow, dev_state["task_id"]).description = "\n  Do it well.\nMore."
    note = raise_note(
        core,
        project_id=dev_state["project_id"],
        task_id=dev_state["task_id"],
        step_id=dev_state["step_id"],
    )
    envelope = note.envelope
    assert envelope["task"]["name"] == f"One (#{dev_state['task_id']})"
    assert envelope["project"]["id"] == dev_state["project_id"]
    assert envelope["step"] == {"id": dev_state["step_id"], "kind": "plan"}
    assert envelope["stages"] == ["design", "plan", "execute", "validate"]
    assert envelope["stage"] == "plan"
    assert envelope["purpose"] == "Do it well."
    urls = [link["url"] for link in envelope["links"]]
    assert urls[:2] == [
        f"#/projects/{dev_state['project_id']}",
        f"#/tasks/{dev_state['task_id']}",
    ]


def test_a_project_note_has_no_task_stage_strip_or_purpose(core, dev_state):
    envelope = raise_note(core, project_id=dev_state["project_id"]).envelope
    assert envelope["task"] is None
    assert envelope["purpose"] is None
    assert envelope["project"]["id"] == dev_state["project_id"]
    assert "plan" in envelope["stages"]


def test_a_note_about_nothing_has_no_envelope(core):
    assert raise_note(core).envelope is None


def test_a_long_description_is_cut(core, dev_state):
    with core.services.transaction() as db:
        db.get_one(TaskRow, dev_state["task_id"]).description = "x" * 500
    note = raise_note(
        core, project_id=dev_state["project_id"], task_id=dev_state["task_id"]
    )
    assert note.envelope["purpose"] == "x" * 200


def test_an_empty_description_has_no_purpose(core, dev_state):
    with core.services.transaction() as db:
        db.get_one(TaskRow, dev_state["task_id"]).description = " \n "
    note = raise_note(
        core, project_id=dev_state["project_id"], task_id=dev_state["task_id"]
    )
    assert note.envelope["purpose"] is None


def test_without_a_step_the_tasks_latest_step_is_the_stage(core, dev_state):
    with core.services.transaction() as db:
        db.add(
            StepRow(
                app="development",
                project_id=dev_state["project_id"],
                task_id=dev_state["task_id"],
                kind="validate",
                state="done",
                input={},
                result=None,
            )
        )
    note = raise_note(
        core, project_id=dev_state["project_id"], task_id=dev_state["task_id"]
    )
    assert note.envelope["stage"] == "validate"


def test_a_retitled_task_leaves_the_raised_header_unchanged(core, dev_state):
    note = raise_note(
        core, project_id=dev_state["project_id"], task_id=dev_state["task_id"]
    )
    before = note.envelope["task"]["name"]
    with core.services.transaction() as db:
        db.get_one(TaskRow, dev_state["task_id"]).title = "Renamed"
        fact = db.scalars(select(FactRow).where(FactRow.type == "NoteRaised")).one()
        raised = payload_of(fact)
        assert isinstance(raised, NoteRaised)
        assert raised.envelope is not None
        assert raised.envelope.task is not None
        assert raised.envelope.task.name == before
        assert db.get_one(NoteRow, note.id).envelope["task"]["name"] == before


def test_the_app_adds_links_and_a_failing_source_still_raises_the_note(
    core, dev_state, monkeypatch
):
    runtime = core.services.apps["development"].runtime
    monkeypatch.setattr(
        type(runtime),
        "note_links",
        lambda *_: [NoteLink(label="Extra", url="http://x")],
    )
    ids = {"project_id": dev_state["project_id"], "task_id": dev_state["task_id"]}
    assert raise_note(core, **ids).envelope["links"][-1]["label"] == "Extra"

    def broken(*_):
        raise RuntimeError

    monkeypatch.setattr(type(runtime), "note_links", broken)
    links = raise_note(core, **ids).envelope["links"]
    assert [link["label"] for link in links] == ["Project", "Task"]


@pytest.mark.usefixtures("dev_state")
def test_a_missing_task_leaves_that_part_empty(core, dev_state):
    envelope = raise_note(
        core, project_id=dev_state["project_id"], task_id=9999
    ).envelope
    assert envelope["task"] is None


def titled(core, dev_state, *, project, task):
    """Set the titles of the Project and the Task; return a Note's ids of them."""
    ids = {"project_id": dev_state["project_id"], "task_id": dev_state["task_id"]}
    with core.services.transaction() as db:
        db.get_one(ProjectRow, ids["project_id"]).title = project
        db.get_one(TaskRow, ids["task_id"]).title = task
    return ids


@pytest.mark.parametrize(
    ("project", "task", "title"),
    [
        ("Widgets", "Finish Task 2", "Merged: Finish Task 2"),
        ("Fix Task 3", "One", "Project design: Fix Task 3"),
        ("Finish", "Finish Task 2", "Merged: Finish Task 2"),
        ("Fix Task 3", "Fix", "Project design: Fix Task 3"),
    ],
)
def test_a_note_may_quote_a_title_that_names_a_task_by_number(
    core, dev_state, project, task, title
):
    ids = titled(core, dev_state, project=project, task=task)
    assert raise_note(core, title=title, **ids).title == title


def test_wording_beside_a_quoted_title_may_not_name_a_task_by_number(core, dev_state):
    ids = titled(core, dev_state, project="Widgets", task="Finish Task 2")
    with pytest.raises(BareTaskNumber, match="Task 5"):
        raise_note(core, title="Task 5 merged: Finish Task 2", **ids)


def test_taking_out_a_title_does_not_make_a_bare_task_number(core, dev_state):
    ids = titled(core, dev_state, project="Widgets", task="One")

    raise_note(core, title="See OneTask 12", **ids)
