"""A stalled Project: nothing running, nothing sequenced. The Manager is asked once."""

import pytest
from manager_support import create_ops, plan_done, review_done

from core.history import FactContext
from core.work import (
    ProjectPauseRequested,
    ProjectRankRequested,
    ProjectUnpauseRequested,
    StepRow,
    TaskAbandonRequested,
)
from development.steps import StepInput


def stalled_by_decline(dev):
    """A Project whose review's plan was declined and its Note cleared; its id."""
    return dev.project_stalled()


def stalled_by_abandoned_tasks(dev):
    """A Project whose review failed and whose new Tasks were all abandoned."""
    project_id = dev.project_at_review()
    dev.finish_step(dev.latest_project_step(project_id).id, review_done(["Gap"]))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Fix"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    for task in dev.build_tasks(project_id):
        if dev.task(task.id).state not in ("abandoned", "done"):
            dev.owner(TaskAbandonRequested(task_id=task.id, reason="Not needed"))
            dev.drive()
    return project_id


def idle_asks(dev, project_id):
    return [
        s
        for s in dev.manage_steps(project_id)
        if StepInput.from_json(s.input).fork == "idle"
    ]


def test_a_declined_plan_change_asks_the_manager_once(dev):
    project_id = stalled_by_decline(dev)

    (step,) = idle_asks(dev, project_id)
    assert StepInput.from_json(step.input).scope_task_id is None
    assert step.state == "pending"


def test_abandoning_new_tasks_that_ran_reviews_again_and_asks_nothing(dev):
    # Their Steps ran since the review, so reviewing again is the plain next
    # move; the Manager is not asked.
    project_id = stalled_by_abandoned_tasks(dev)

    assert dev.latest_project_step(project_id).kind == "review"
    assert idle_asks(dev, project_id) == []


def test_a_review_move_is_a_note_first_and_starts_no_step_until_do_it(dev):
    project_id = stalled_by_decline(dev)
    steps_before = len(dev.project_steps(project_id))

    dev.manage(project_id, "review", "The recommendations look done.")

    assert len(dev.project_steps(project_id)) == steps_before
    (note,) = dev.notes(state="open", kind="decide", project_id=project_id)
    assert "do_it" in [r["id"] for r in note.responses]
    dev.answer(note.id, "do_it")
    dev.drive()
    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("review", "pending")
    assert StepInput.from_json(step.input).owner_asked


def test_the_same_stall_with_no_owner_act_is_not_asked_again(dev):
    project_id = stalled_by_decline(dev)
    dev.manage(project_id, "review", "Maybe.")
    asked = len(dev.manage_steps(project_id))

    dev.drive()
    with dev.tx() as db:
        dev.manager.pump(db, project_id)
        dev.manager.pump(db, project_id)
    dev.drive()

    assert len(dev.manage_steps(project_id)) == asked


def test_an_owner_act_allows_another_ask(dev):
    project_id = stalled_by_decline(dev)
    dev.manage(project_id, "none", "Nothing is left.")
    asked = len(dev.manage_steps(project_id))

    note = dev.raise_note("Try again please", project_id=project_id)
    dev.drive()
    # The owner's Note is its own fork, not the idle one.
    assert len(dev.manage_steps(project_id)) == asked + 1
    assert StepInput.from_json(dev.latest_manage(project_id).input).fork == (
        "owner_note"
    )
    assert dev.note(note).state == "cleared"


def owner_on_project(dev, request):
    """Submit as the client does: the owner, with the Project in the context."""
    context = FactContext(
        principal="owner", app="development", project_id=request.project_id
    )
    with dev.tx() as db:
        dev.services.router.submit(db, request, context)
    dev.drive()


@pytest.mark.parametrize(
    "requests",
    [
        [lambda project_id: ProjectRankRequested(project_id=project_id, rank=1)],
        [
            lambda project_id: ProjectPauseRequested(project_id=project_id),
            lambda project_id: ProjectUnpauseRequested(project_id=project_id),
        ],
    ],
    ids=["rank", "pause"],
)
def test_scheduling_a_stalled_project_does_not_ask_again(dev, requests):
    project_id = stalled_by_decline(dev)
    dev.manage(project_id, "none", "Nothing is left.")

    for request in requests:
        owner_on_project(dev, request(project_id))

    assert len(idle_asks(dev, project_id)) == 1


def test_a_project_that_stalls_while_paused_is_asked_about_once_unpaused(dev):
    project_id = dev.project_at_review()
    dev.finish_step(dev.latest_project_step(project_id).id, review_done(["Gap"]))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Fix"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "decline")
    dev.drive()
    owner_on_project(dev, ProjectPauseRequested(project_id=project_id))
    decide = dev.open_note(kind="decide", project_id=project_id)
    with dev.tx() as db:
        dev.manager.clear_note(db, decide.id, "The owner dismissed it")
    dev.drive()
    assert idle_asks(dev, project_id) == []

    owner_on_project(dev, ProjectUnpauseRequested(project_id=project_id))

    assert len(idle_asks(dev, project_id)) == 1


def test_none_is_seen_once_in_an_info_note_and_not_asked_again(dev):
    project_id = stalled_by_decline(dev)

    dev.manage(project_id, "none", "Nothing is left to do.")
    with dev.tx() as db:
        dev.manager.pump(db, project_id)
    dev.drive()

    (info,) = [
        n for n in dev.notes(kind="info") if n.title.startswith("Manager: nothing")
    ]
    assert "Nothing is left to do." in info.body_md
    assert len(idle_asks(dev, project_id)) == 1
    assert dev.project(project_id).state == "active"


def test_a_design_move_starts_a_design_step_only_after_do_it(dev):
    project_id = stalled_by_decline(dev)

    dev.manage(project_id, "design", "The decline says the design is wrong.")

    assert dev.latest_project_step(project_id).kind == "manage"
    (note,) = dev.notes(state="open", kind="decide", project_id=project_id)
    dev.answer(note.id, "do_it")
    dev.drive()
    assert dev.latest_project_step(project_id).kind == "design"


def test_a_project_with_a_pending_step_is_not_idle(dev):
    project_id = dev.project_at_review()

    assert dev.latest_project_step(project_id).kind == "review"
    assert idle_asks(dev, project_id) == []


def test_a_project_with_an_open_task_is_not_idle(dev):
    project_id = dev.project_with_tasks("One", "Two")

    with dev.tx() as db:
        dev.manager.pump(db, project_id)
    dev.drive()

    assert idle_asks(dev, project_id) == []


def test_a_project_with_an_open_decide_note_is_not_asked(dev):
    project_id = stalled_by_decline(dev)
    dev.manage(project_id, "design", "The design is wrong.")
    (note,) = dev.notes(state="open", kind="decide", project_id=project_id)

    with dev.tx() as db:
        dev.manager.pump(db, project_id)
    dev.drive()

    assert dev.note(note.id).state == "open"
    assert len(idle_asks(dev, project_id)) == 1


def test_the_idle_situation_holds_the_review_and_the_plan_after_it(dev, tmp_path):
    project_id = dev.project_stalled(
        ("The design names one repo.",), "No Task fixes it."
    )
    step = dev.latest_manage(project_id)

    with dev.tx() as db:
        sessions = dev.services.apps["development"].runtime.sessions
        spec = sessions.spec(
            db, db.get_one(StepRow, step.id), tmp_path, tmp_path / "out.json"
        )

    assert "The design names one repo." in spec.prompt
    assert "No Task fixes it." in spec.prompt
    assert "Fork: idle" in spec.prompt
