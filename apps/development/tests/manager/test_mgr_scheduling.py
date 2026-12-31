from manager_support import (
    create_ops,
    needs_input,
    plan_done,
    review_done,
    task_plan_done,
)
from session_support import subscriber_runner

from core.history import FactContext, FactRow, append
from core.inbox import NoteRaised
from core.work import (
    ProjectPauseRequested,
    ProjectUnpauseRequested,
    TaskAbandonRequested,
)
from core.work.sessions.runner import SessionRunner
from development.manager import schedule
from development.manager.notes import (
    beyond_flag_note,
    info_note,
    steer_flag_note,
)
from development.outcomes import Flag, ProjectPlanOutcome


def next_task_id(db, project_id):
    task = schedule.next_task(db, project_id)
    return None if task is None else task.id


def test_one_session_per_project(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)

    dev.finish_step(dev.latest_step(one.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=one.id).id, "approve")
    dev.drive()

    assert dev.steps(task_id=two.id) == []
    assert dev.task(two.id).state == "ready"
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)
        assert next_task_id(db, project_id) == two.id

    other_id = dev.project_with_tasks("Elsewhere")
    with dev.tx() as db:
        startable = SessionRunner(
            dev.services, {}, subscriber_runner(dev.services)
        ).startable(db)
    assert {s.project_id for s in startable} == {project_id, other_id}


def test_a_paused_project_starts_no_task_until_unpaused(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)
    dev.complete_task(one.id)
    replan = dev.latest_project_step(project_id)
    dev.owner(ProjectPauseRequested(project_id=project_id))
    dev.finish_step(replan.id, plan_done())
    dev.drive()
    assert dev.task(two.id).state == "ready"
    assert dev.steps(task_id=two.id) == []

    dev.owner(ProjectUnpauseRequested(project_id=project_id))
    dev.drive()
    assert dev.task(two.id).state == "active"
    assert [step.state for step in dev.steps(task_id=two.id)] == ["pending"]


def test_a_paused_project_keeps_what_its_running_session_did(dev):
    """The next Step is recorded, and waits."""
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)
    running = dev.latest_step(one.id)
    dev.activate_step(running.id)
    dev.owner(ProjectPauseRequested(project_id=project_id))
    dev.finish_step(running.id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=one.id).id, "approve")
    dev.drive()

    following = dev.latest_step(one.id)
    assert (following.id > running.id, following.state) == (True, "pending")


def test_plan_step_runs_while_task_held(dev):
    t = dev.task_at_merge_gate()
    assert dev.task(t.id).state == "blocked"

    dev.raise_note("What next?", project_id=t.project_id)
    dev.drive()

    plan = dev.latest_project_step(t.project_id)
    assert plan.state == "pending"
    with dev.tx() as db:
        startable = SessionRunner(
            dev.services, {}, subscriber_runner(dev.services)
        ).startable(db)
    assert [s.id for s in startable] == [plan.id]


def test_next_task_waits_for_held_project_plan(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("One"))
    )
    dev.drive()

    assert dev.tasks(project_id) == []
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)
        assert next_task_id(db, project_id) is None


def test_next_task_lowest_ready_position(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)

    assert dev.task(one.id).state == "active"
    with dev.tx() as db:
        assert next_task_id(db, project_id) == two.id


def test_next_task_waits_for_project_plan_answer(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        needs_input("Which dir?", ProjectPlanOutcome),
    )
    dev.drive()
    dev.manage(project_id, "none", "Only the owner knows.")

    assert dev.tasks(project_id) == []
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)

    dev.answer(dev.open_note(kind="question").id, "answer", "here")
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("One"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()

    (one,) = dev.build_tasks(project_id)
    assert dev.latest_step(one.id).kind == "design"


def test_next_task_waits_for_project_plan_decide(dev):
    project_id = dev.new_project()
    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()

    assert dev.open_note(kind="decide", project_id=project_id).task_id is None
    assert dev.tasks(project_id) == []
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)


def test_restart_note_does_not_hold_scheduling(dev):
    t = dev.task_at_merge_gate({"apps/development/x.py": "x = 1\n"})
    dev.answer(dev.open_note(kind="review", task_id=t.id).id, "approve")
    dev.drive()
    assert dev.open_note(kind="decide").task_id == t.id

    review = dev.latest_project_step(t.project_id)
    assert (review.kind, review.state) == ("review", "pending")


def test_pump_after_owner_asked_empty_plan_change(dev):
    t = dev.task_at_merge_gate()
    dev.answer(dev.open_note(kind="review", task_id=t.id).id, "approve")
    dev.drive()
    review = dev.latest_project_step(t.project_id)
    assert review.kind == "review"
    dev.raise_note("Anything else?", project_id=t.project_id)
    dev.drive()
    dev.manage_approved(t.project_id, "plan", "A plan check.")
    asked = dev.latest_project_step(t.project_id)
    assert asked.id != review.id

    dev.finish_step(asked.id, plan_done())
    dev.drive()

    assert dev.notes(kind="info")[-1].title == "No plan change: Add widgets"
    reviews = [s for s in dev.project_steps(t.project_id) if s.kind == "review"]
    assert [s.id for s in reviews] == [review.id]


def test_pump_after_fact_without_reaction(dev):
    project_id = dev.project_with_tasks("One", "Two")
    (one, two) = dev.build_tasks(project_id)
    dev.complete_task(one.id)
    dev.owner(TaskAbandonRequested(task_id=two.id, reason="Not needed"))
    dev.drive()
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    with dev.tx() as db:
        append(
            db,
            NoteRaised(
                note_id=dev.last_fact_id(),
                raised_by="manager:development",
                app="development",
                kind="info",
                title="FYI",
                body_md="FYI",
                responses=[],
                priority="low",
                provenance={},
                project_id=project_id,
                task_id=None,
                request_id=None,
                subject={},
                target_project_id=None,
            ),
            FactContext(
                principal="core:inbox", app="development", project_id=project_id
            ),
        )
    with dev.tx() as db:
        assert db.get_one(FactRow, dev.last_fact_id()).type == "NoteRaised"

    dev.drive()

    review = dev.latest_project_step(project_id)
    assert (review.kind, review.state) == ("review", "pending")


def test_pending_step_of_abandoned_task_does_not_hold_project(dev):
    project_id = dev.project_with_tasks("One", "Two")
    (one, two) = dev.build_tasks(project_id)
    dev.complete_task(one.id)
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()
    assert dev.latest_step(two.id).state == "pending"

    dev.owner(TaskAbandonRequested(task_id=two.id, reason="Changed my mind"))
    dev.drive()

    assert dev.latest_step(two.id).state == "pending"
    review = dev.latest_project_step(project_id)
    assert (review.kind, review.state) == ("review", "pending")


def test_pending_step_of_merged_task_does_not_hold_project(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()
    dev.manage_approved(
        t.project_id,
        "execute",
        "A change.",
        item_ids=dev.unhandled_item_ids(t.id),
    )
    assert (dev.latest_step(t.id).kind, dev.latest_step(t.id).state) == (
        "execute",
        "pending",
    )

    dev.github.merge_on_github(t.repo, t.pr_number, "robbie-sp")
    dev.sweep()
    dev.drive()
    assert dev.task(t.id).state == "done"

    review = dev.latest_project_step(t.project_id)
    assert (review.kind, review.state) == ("review", "pending")


def raise_flag(dev, step, *, steer):
    flag = Flag(what="A thing.", why="It matters.", suggestion="Do it.", steer=steer)
    with dev.tx() as db:
        step = db.get_one(type(step), step.id)
        dev.manager.note(
            db, (steer_flag_note if steer else beyond_flag_note)(step, flag)
        )


def test_open_flags_are_the_open_steer_and_beyond_flag_notes_of_the_project(dev):
    project_id = dev.project_with_tasks("One")
    other_id = dev.project_with_tasks("Other")
    (one,) = dev.build_tasks(project_id)
    step = dev.latest_step(one.id)
    raise_flag(dev, step, steer=True)
    raise_flag(dev, step, steer=False)
    dev.drive()
    answered = dev.open_note(kind="info", project_id=project_id)
    dev.answer(answered.id, "dismiss")
    raise_flag(dev, step, steer=False)
    dev.drive()
    raise_flag(dev, dev.latest_step(dev.build_tasks(other_id)[0].id), steer=False)
    dev.drive()
    with dev.tx() as db:
        schedule_notes = schedule.open_flags(db, project_id)
        assert [
            n.provenance.get("steer") or n.provenance.get("flag")
            for n in schedule_notes
        ] == [
            "flag",
            "beyond",
        ]
        assert all(
            n.state == "open" and n.project_id == project_id for n in schedule_notes
        )


def test_a_merged_info_note_is_not_a_flag(dev):
    project_id = dev.project_with_tasks("One")
    with dev.tx() as db:
        dev.manager.note(db, info_note("Merged", "done", project_id=project_id))
    dev.drive()
    with dev.tx() as db:
        assert schedule.open_flags(db, project_id) == []


def test_latest_review_and_last_task_step_id(dev):
    project_id = dev.project_with_tasks("One")
    with dev.tx() as db:
        assert schedule.latest_review(db, project_id) is None
        (one,) = dev.build_tasks(project_id)
        assert schedule.last_task_step_id(db, project_id) == dev.latest_step(one.id).id
    empty = dev.new_project()
    with dev.tx() as db:
        assert schedule.last_task_step_id(db, empty) is None


def test_any_task_done_and_whether_a_review_was_put_to_the_owner(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)
    with dev.tx() as db:
        assert not schedule.any_task_done(db, project_id)
    dev.complete_task(one.id)
    with dev.tx() as db:
        assert schedule.any_task_done(db, project_id)
        review = schedule.latest_review(db, project_id)
        assert review is not None
        assert not schedule.review_gated(db, review)
    dev.finish_step(review.id, review_done())
    dev.drive()
    with dev.tx() as db:
        assert schedule.review_gated(db, db.get_one(type(review), review.id))


def test_review_round_counts_plan_steps_of_recommendations_since_a_reopen(dev):
    project_id = dev.project_at_review()
    with dev.tx() as db:
        assert schedule.review_round(db, project_id) == 1
    dev.finish_step(dev.latest_project_step(project_id).id, review_done(["Gap"]))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    with dev.tx() as db:
        assert schedule.review_round(db, project_id) == 2
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Fix"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    dev.complete_task(fix.id)
    dev.finish_step(dev.latest_project_step(project_id).id, review_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    assert dev.project(project_id).state == "done"
    with dev.tx() as db:
        assert schedule.review_round(db, project_id) == 2

    # A new Task reopens the Project: the rounds count again from 1.
    dev.raise_note("Add one more", project_id=project_id)
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("More"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    assert len(dev.payloads("ProjectReopened")) == 1
    with dev.tx() as db:
        assert schedule.review_round(db, project_id) == 1
