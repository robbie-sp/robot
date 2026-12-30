"""The Project review Step, its gate `accept_project` and what follows from it."""

from manager_support import (
    FULL_CHECK,
    create_ops,
    needs_input,
    plan_done,
    recommendation,
    report,
    review_done,
    validate_done,
)

from core.work import ProjectAbandonRequested, StepAcceptRequested, TaskCreateRequested
from development.manager import schedule
from development.manager.notes import (
    beyond_flag_note,
    info_note,
    steer_flag_note,
)
from development.manager.retire import retire_closing_review
from development.outcomes import Flag, ProjectReviewOutcome
from development.steps import StepInput

GATE = "accept_project"


def reviewing(dev):
    """A Project whose only Task is done; return its id and pending review Step."""
    project_id = dev.project_at_review()
    return project_id, dev.latest_project_step(project_id)


def held_at_gate(dev, outcome=None):
    project_id, step = reviewing(dev)
    dev.finish_step(step.id, outcome or review_done())
    dev.drive()
    return project_id, step


def accepts(dev):
    """The Requests that accept a Project review Step."""
    return [p for p in dev.payloads("StepAcceptRequested") if p.gate_name == GATE]


def review_steps(dev, project_id):
    return [s for s in dev.project_steps(project_id) if s.kind == "review"]


def plan_steps(dev, project_id):
    return [s for s in dev.project_steps(project_id) if s.kind == "plan"]


def review_note(dev, project_id):
    return dev.open_note(kind="review", project_id=project_id)


def approve(dev, project_id):
    dev.answer(review_note(dev, project_id).id, "approve")
    dev.drive()


def flagged_pass(*, steer=False):
    flag = Flag(what="A thing.", why="It matters.", suggestion="Do it.", steer=steer)
    return ProjectReviewOutcome(
        status="done",
        summary="Reviewed: pass",
        verdict="pass",
        report=report(),
        check=FULL_CHECK,
        flags=[flag],
    )


def beyond_flag(dev, project_id):
    """Raise a beyond flag on the Project's latest Step, as a Task's would be."""
    step = dev.latest_project_step(project_id)

    flag = Flag(what="A thing.", why="It matters.", suggestion="Do it.")
    with dev.tx() as db:
        dev.manager.note(db, beyond_flag_note(db.get_one(type(step), step.id), flag))
    dev.drive()
    return dev.open_note(kind="info", project_id=project_id)


def first_of_two_done(dev):
    """A Project of two Tasks, the first done and the plan revisited after it.

    Return the Project id and the second Task.
    """
    project_id = dev.project_with_tasks("One", "Two")
    (one, two) = dev.build_tasks(project_id)
    dev.complete_task(one.id)
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()
    return project_id, two


def open_flags(dev, project_id):
    return [
        n
        for n in dev.notes(state="open", project_id=project_id)
        if n.provenance.get("flag") == "beyond" or n.provenance.get("steer") == "flag"
    ]


# The trigger


def test_the_last_task_done_starts_the_review_not_completion(dev):
    project_id, step = reviewing(dev)

    assert (step.kind, step.task_id, step.state) == ("review", None, "pending")
    assert StepInput.from_json(step.input) == StepInput()
    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.project(project_id).state == "active"


def test_no_review_starts_while_a_task_is_open(dev):
    project_id = dev.project_with_tasks("One", "Two")
    (one, _) = dev.build_tasks(project_id)
    dev.complete_task(one.id)

    assert review_steps(dev, project_id) == []


def test_pumping_twice_starts_one_review_step(dev):
    project_id, _ = reviewing(dev)

    for _ in range(2):
        with dev.tx() as db:
            dev.manager.pump(db, project_id)
        dev.drive()

    assert len(review_steps(dev, project_id)) == 1


def test_an_abandoned_project_starts_no_review_step(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)
    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="No"))
    dev.drive()

    assert review_steps(dev, project_id) == []
    assert dev.task(one.id).state == "abandoned"


def test_a_project_with_every_task_abandoned_has_nothing_to_review(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)

    dev.owner_abandons_task(one.id)

    # Stalled, not reviewed: the Manager is asked, once.
    assert review_steps(dev, project_id) == []
    (asked,) = [s for s in dev.project_steps(project_id) if s.kind == "manage"]
    assert StepInput.from_json(asked.input).fork == "idle"
    with dev.tx() as db:
        dev.manager.pump(db, project_id)
    dev.drive()
    assert len([s for s in dev.project_steps(project_id) if s.kind == "manage"]) == 1


def test_a_review_waits_for_a_task_that_is_not_done_yet(dev):
    project_id, two = first_of_two_done(dev)
    dev.owner_abandons_task(two.id)

    (step,) = review_steps(dev, project_id)
    assert step.state == "pending"


# The gate


def test_a_review_is_held_at_accept_project_with_a_review_note(dev):
    outcome = review_done(
        [
            "A duplicated helper",
            recommendation("Pitfall", rec_id="1:2", kind="pitfall"),
        ],
        observations=["The design is followed."],
    )
    project_id, step = held_at_gate(dev, outcome)

    _, accept, request = dev.last_request("StepAcceptRequested")
    assert (accept.gate_name, request.state, accept.step_id) == (GATE, "held", step.id)
    note = review_note(dev, project_id)
    assert note.title == "Project review: Add widgets"
    assert "**Round 1.**" in note.body_md
    assert "**Verdict on the design:** fail" in note.body_md
    assert "Reviewed the Project" in note.body_md
    assert "`platform/check` exited 0: 9 passed" in note.body_md
    assert "- The design is followed." in note.body_md
    assert "- [1:1] change — A duplicated helper" in note.body_md
    assert "- [1:2] pitfall — Pitfall" in note.body_md
    assert "Links" not in note.body_md
    assert note.envelope["stage"] == "review"
    assert [r["id"] for r in note.responses] == [
        "approve",
        "request_changes",
        "abandon_project",
    ]
    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.payloads("TaskBlockRequested") == []


def test_a_recommendation_with_no_path_reads_in_the_note_and_the_plan_input(dev):
    project_id, _ = held_at_gate(dev, review_done(["A Project-wide gap"]))

    assert "- [1:1] change — A Project-wide gap" in review_note(dev, project_id).body_md
    approve(dev, project_id)
    (rec,) = StepInput.from_json(
        dev.latest_project_step(project_id).input
    ).recommendations
    assert (rec.path, rec.line) == (None, None)


def test_a_clean_review_says_it_has_no_recommendations(dev):
    project_id, _ = held_at_gate(dev)

    body = review_note(dev, project_id).body_md
    assert "**Verdict on the design:** pass" in body
    assert "**Recommendations**\n\nNone." in body


def test_approving_a_clean_pass_ends_the_project_once_and_tells_the_owner(dev):
    project_id, _ = held_at_gate(dev)

    approve(dev, project_id)

    assert dev.project(project_id).state == "done"
    assert len(dev.payloads("ProjectCompleteRequested")) == 1
    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "Project complete: Add widgets" in titles
    assert len(review_steps(dev, project_id)) == 1


def test_requesting_changes_reviews_again_with_the_feedback(dev):
    project_id, _ = held_at_gate(dev)

    dev.answer(review_note(dev, project_id).id, "request_changes", "Look at the docs")
    dev.drive()

    _, second = review_steps(dev, project_id)
    assert second.state == "pending"
    assert StepInput.from_json(second.input).feedback == "Look at the docs"
    dev.finish_step(second.id, review_done())
    dev.drive()
    approve(dev, project_id)
    assert dev.project(project_id).state == "done"
    assert len(dev.payloads("ProjectCompleteRequested")) == 1


def test_abandoning_the_project_at_the_gate_works(dev):
    project_id, _ = held_at_gate(dev)

    dev.answer(review_note(dev, project_id).id, "abandon_project")
    dev.drive()

    assert dev.project(project_id).state == "abandoned"
    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.notes(state="open", kind="review") == []


def test_at_act_and_report_a_clean_pass_completes_at_once(dev):
    dev.set_level(GATE, "act_and_report")
    project_id, step = reviewing(dev)

    dev.finish_step(step.id, review_done())
    dev.drive()

    assert dev.project(project_id).state == "done"
    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "Project reviewed: Add widgets" in titles
    assert "Project complete: Add widgets" in titles


def test_a_failed_review_step_reruns(dev):
    project_id, step = reviewing(dev)

    dev.fail_step(step.id)
    dev.drive()

    assert len(review_steps(dev, project_id)) == 2


def test_an_interrupted_review_step_reruns(dev):
    project_id, step = reviewing(dev)

    dev.interrupt_step(step.id)
    dev.drive()

    assert len(review_steps(dev, project_id)) == 2


def test_a_review_that_fails_twice_asks_the_owner_to_decide(dev):
    project_id, step = reviewing(dev)
    dev.fail_step(step.id)
    dev.drive()
    dev.fail_step(review_steps(dev, project_id)[-1].id)
    dev.drive()

    note = dev.open_note(kind="decide", project_id=project_id)
    assert note.title == "The review Step failed twice"
    dev.answer(note.id, "retry")
    dev.drive()
    assert len(review_steps(dev, project_id)) == 3


def test_needs_input_raises_the_question_note(dev):
    project_id, step = reviewing(dev)

    dev.finish_step(step.id, needs_input("Which branch?", ProjectReviewOutcome))
    dev.drive()
    dev.manage(project_id, "none", "Only the owner knows.")

    note = dev.open_note(kind="question", project_id=project_id)
    assert "Which branch?" in note.body_md
    assert accepts(dev) == []


def test_a_result_after_the_project_was_abandoned_is_ignored(dev):
    project_id, step = reviewing(dev)
    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="No"))
    dev.drive()

    dev.finish_step(step.id, review_done())
    dev.drive()

    assert accepts(dev) == []


# Recommendations


def test_approving_recommendations_starts_one_plan_step_with_them(dev):
    project_id, step = held_at_gate(dev, review_done(["Gap A", "Gap B"]))

    approve(dev, project_id)

    (plan,) = plan_steps(dev, project_id)[-1:]
    assert (plan.kind, plan.state) == ("plan", "pending")
    inp = StepInput.from_json(plan.input)
    assert [r.problem for r in inp.recommendations] == ["Gap A", "Gap B"]
    assert (inp.owner_asked, inp.review_step_id) == (True, step.id)
    assert "Plan a Task for each recommendation" in (inp.owner_text or "")
    assert dev.project(project_id).state == "active"
    assert dev.payloads("ProjectCompleteRequested") == []


def test_a_pass_with_a_recommendation_is_planned_too(dev):
    project_id, _step = held_at_gate(
        dev, review_done([recommendation("Pitfall", kind="pitfall")], verdict="pass")
    )

    approve(dev, project_id)

    inp = StepInput.from_json(plan_steps(dev, project_id)[-1].input)
    assert [(r.kind, r.problem) for r in inp.recommendations] == [
        ("pitfall", "Pitfall")
    ]
    assert dev.project(project_id).state == "active"


def test_the_recommended_tasks_run_and_the_review_runs_again(dev):
    project_id, _step = held_at_gate(dev, review_done(["Gap"]))
    approve(dev, project_id)
    dev.finish_step(
        plan_steps(dev, project_id)[-1].id, plan_done(create_ops("Fix"), "Plan it")
    )
    dev.drive()
    _, _, request = dev.last_request("ProjectPlanChangeRequested")
    assert (request.gate, request.state) == ("change_project_plan", "held")
    assert len(review_steps(dev, project_id)) == 1

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    assert dev.steps(task_id=fix.id)[0].kind == "design"
    assert len(review_steps(dev, project_id)) == 1

    dev.complete_task(fix.id)

    assert len(review_steps(dev, project_id)) == 2
    assert dev.latest_project_step(project_id).state == "pending"
    with dev.tx() as db:
        assert schedule.review_round(db, project_id) == 2


def test_a_second_round_with_recommendations_offers_to_accept_as_it_is(dev):
    project_id, _ = held_at_gate(dev, review_done(["Gap"]))
    first = review_note(dev, project_id)
    assert "accept_project" not in [r["id"] for r in first.responses]
    approve(dev, project_id)
    dev.finish_step(plan_steps(dev, project_id)[-1].id, plan_done(create_ops("Fix")))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    dev.complete_task(fix.id)

    dev.finish_step(
        dev.latest_project_step(project_id).id, review_done(["Still a gap"])
    )
    dev.drive()

    note = review_note(dev, project_id)
    assert "**Round 2.**" in note.body_md
    assert [(r["id"], r["label"]) for r in note.responses] == [
        ("approve", "Approve: plan another round"),
        ("request_changes", "Request changes"),
        ("accept_project", "Accept the Project as it is"),
        ("abandon_project", "Abandon project"),
    ]


def test_accepting_the_project_as_it_is_completes_it(dev):
    project_id, _ = second_round_at_gate(dev)

    dev.answer(review_note(dev, project_id).id, "accept_project")
    dev.drive()

    assert dev.project(project_id).state == "done"
    assert len(dev.payloads("ProjectCompleteRequested")) == 1
    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "Project complete: Add widgets" in titles
    assert len(plan_steps(dev, project_id)) == 2


def second_round_at_gate(dev):
    """A Project whose second review, with a recommendation, waits at its gate."""
    project_id, _step = held_at_gate(dev, review_done(["Gap"]))
    approve(dev, project_id)
    dev.finish_step(plan_steps(dev, project_id)[-1].id, plan_done(create_ops("Fix")))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    dev.complete_task(fix.id)
    step = dev.latest_project_step(project_id)
    dev.finish_step(step.id, review_done(["Still a gap"]))
    dev.drive()
    return project_id, step


def test_a_second_round_that_is_clean_offers_only_approve(dev):
    project_id, _step = held_at_gate(dev, review_done(["Gap"]))
    approve(dev, project_id)
    dev.finish_step(plan_steps(dev, project_id)[-1].id, plan_done(create_ops("Fix")))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    dev.complete_task(fix.id)
    dev.finish_step(dev.latest_project_step(project_id).id, review_done())
    dev.drive()

    note = review_note(dev, project_id)
    assert "**Round 2.**" in note.body_md
    assert [r["id"] for r in note.responses] == [
        "approve",
        "request_changes",
        "abandon_project",
    ]
    approve(dev, project_id)
    assert dev.project(project_id).state == "done"


def test_a_plan_with_no_task_for_the_recommendations_asks_the_owner(dev):
    project_id, _step = held_at_gate(dev, review_done(["Gap"]))
    approve(dev, project_id)

    dev.finish_step(
        plan_steps(dev, project_id)[-1].id, plan_done(summary="Each one is wrong")
    )
    dev.drive()

    note = dev.open_note(kind="decide", project_id=project_id)
    assert note.title == "No Tasks from the review"
    assert "found nothing in the review's recommendations to plan" in note.why
    assert "Each one is wrong" in note.body_md
    assert [r["id"] for r in note.responses] == [
        "accept_project",
        "guidance",
        "abandon_project",
    ]
    assert dev.notes(kind="info", project_id=project_id) == []
    dev.answer(note.id, "accept_project")
    dev.drive()
    assert dev.project(project_id).state == "done"


def test_guidance_on_that_note_plans_again_with_the_recommendations(dev):
    project_id, step = held_at_gate(dev, review_done(["Gap"]))
    approve(dev, project_id)
    dev.finish_step(plan_steps(dev, project_id)[-1].id, plan_done())
    dev.drive()

    dev.answer(
        dev.open_note(kind="decide", project_id=project_id).id,
        "guidance",
        "Make the first one a Task.",
    )
    dev.drive()

    again = plan_steps(dev, project_id)[-1]
    inp = StepInput.from_json(again.input)
    assert inp.guidance == "Make the first one a Task."
    assert (inp.review_step_id, [r.id for r in inp.recommendations]) == (
        step.id,
        ["1:1"],
    )
    assert again.state == "pending"


def test_a_declined_plan_for_the_recommendations_asks_the_same_question(dev):
    project_id, _ = held_at_gate(dev, review_done(["Gap"]))
    approve(dev, project_id)
    dev.finish_step(plan_steps(dev, project_id)[-1].id, plan_done(create_ops("Fix")))
    dev.drive()

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "decline")
    dev.drive()

    note = dev.open_note(kind="decide", project_id=project_id)
    assert note.title == "No Tasks from the review"
    assert "You declined the plan" in note.why
    assert len(review_steps(dev, project_id)) == 1
    assert dev.project(project_id).state == "active"
    # The open Note holds the Project: the Manager is not asked as well.
    assert [s for s in dev.project_steps(project_id) if s.kind == "manage"] == []


def test_accept_project_settings_still_apply_to_the_review(dev):
    dev.set_level(GATE, "act_and_report")
    project_id, step = reviewing(dev)

    dev.finish_step(step.id, review_done(["Gap"]))
    dev.drive()

    (plan,) = plan_steps(dev, project_id)[-1:]
    assert StepInput.from_json(plan.input).review_step_id == step.id
    assert dev.project(project_id).state == "active"


def test_a_plan_step_without_recommendations_keeps_the_no_change_note(dev):
    project_id = dev.project_with_tasks("One")
    dev.raise_note("Anything to change?", project_id=project_id)
    dev.drive()
    dev.manage_approved(project_id, "plan", "Check the plan.")

    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "No plan change: Add widgets" in titles


# A Task added while the review waits


def test_a_task_added_at_the_gate_stops_a_clean_pass_completing_the_project(dev):
    project_id, _step = held_at_gate(dev)
    dev.raise_note("Add one more", project_id=project_id)
    dev.drive()
    dev.manage_approved(project_id, "plan", "A new Task.")
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("More"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()

    # The Request waits at its gate, so the new Task waits too.
    assert [t.state for t in dev.build_tasks(project_id)] == ["done", "ready"]
    dev.answer(review_note(dev, project_id).id, "approve")
    dev.drive()

    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.project(project_id).state == "active"
    (more,) = [t for t in dev.build_tasks(project_id) if t.title == "More"]
    assert dev.steps(task_id=more.id)[0].kind == "design"
    dev.complete_task(more.id)
    assert len(review_steps(dev, project_id)) == 2
    assert dev.latest_project_step(project_id).state == "pending"


# Flags


def test_an_open_flag_holds_the_review_until_answered(dev):
    project_id, two = first_of_two_done(dev)
    flag = beyond_flag(dev, project_id)

    dev.complete_task(two.id)
    assert review_steps(dev, project_id) == []

    dev.answer(flag.id, "dismiss")
    dev.drive()

    assert len(review_steps(dev, project_id)) == 1


def test_a_steer_flag_holds_it_too(dev):
    project_id, two = first_of_two_done(dev)
    step = dev.latest_project_step(project_id)

    with dev.tx() as db:
        flag = Flag(what="A.", why="B.", suggestion="C.", steer=True)
        dev.manager.note(db, steer_flag_note(db.get_one(type(step), step.id), flag))
    dev.drive()
    dev.complete_task(two.id)
    assert review_steps(dev, project_id) == []

    dev.answer(dev.open_note(kind="question", project_id=project_id).id, "acknowledge")
    dev.drive()

    assert len(review_steps(dev, project_id)) == 1


def test_a_merged_info_note_does_not_hold_it(dev):
    project_id = dev.project_with_tasks("One")
    with dev.tx() as db:
        dev.manager.note(db, info_note("Merged: X", "done", project_id=project_id))
    dev.drive()

    (one,) = dev.build_tasks(project_id)
    dev.complete_task(one.id)

    assert len(review_steps(dev, project_id)) == 1


def test_a_flag_in_the_review_is_a_recommendation_not_a_flag_note(dev):
    project_id, step = reviewing(dev)
    tasks_before = len(dev.tasks(project_id))

    dev.finish_step(step.id, flagged_pass())
    dev.drive()

    assert open_flags(dev, project_id) == []
    assert dev.manage_steps(project_id) == []
    assert len(dev.tasks(project_id)) == tasks_before
    note = review_note(dev, project_id)
    assert "- [flag:1] change — A thing." in note.body_md
    approve(dev, project_id)
    inp = StepInput.from_json(plan_steps(dev, project_id)[-1].input)
    assert [(r.id, r.problem, r.fix) for r in inp.recommendations] == [
        ("flag:1", "A thing.", "Do it.")
    ]


def test_a_steer_flag_in_the_review_is_a_recommendation_too(dev):
    project_id, step = reviewing(dev)

    dev.finish_step(step.id, flagged_pass(steer=True))
    dev.drive()

    assert dev.notes(state="open", kind="question", project_id=project_id) == []
    assert "[flag:1]" in review_note(dev, project_id).body_md


def test_a_review_done_while_a_flag_is_open_waits_until_it_is_answered(dev):
    project_id, step = reviewing(dev)
    flag = beyond_flag(dev, project_id)

    dev.finish_step(step.id, review_done())
    dev.drive()

    assert accepts(dev) == []
    dev.answer(flag.id, "dismiss")
    dev.drive()

    _, accept, request = dev.last_request("StepAcceptRequested")
    assert (accept.step_id, request.state) == (step.id, "held")
    assert len(accepts(dev)) == 1
    assert len(review_steps(dev, project_id)) == 1


def test_accepting_a_flag_plans_first_and_the_review_follows_the_plan(dev):
    project_id, step = reviewing(dev)
    flag = beyond_flag(dev, project_id)
    dev.finish_step(step.id, review_done())
    dev.drive()
    assert accepts(dev) == []

    dev.answer(flag.id, "accept")
    dev.drive()
    dev.manage_approved(project_id, "plan", "Act on the flag.")
    plan = dev.latest_project_step(project_id)
    assert plan.kind == "plan"
    assert accepts(dev) == []

    dev.finish_step(plan.id, plan_done(summary="Nothing to change"))
    dev.drive()

    _, accept, _ = dev.last_request("StepAcceptRequested")
    assert accept.step_id == step.id
    assert len(review_steps(dev, project_id)) == 1


def test_the_review_note_is_withdrawn_with_the_project(dev):
    project_id, _ = held_at_gate(dev, review_done(["Gap"]))
    note = review_note(dev, project_id)

    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="No"))
    dev.drive()

    assert dev.note(note.id).state == "cleared"
    assert dev.request(note.request_id).state == "withdrawn"
    assert dev.project(project_id).state == "abandoned"


# The upgrade of Projects in flight


def old_closing_task(dev, project_id):
    """Create the closing Task a Project begun before the Project review has."""
    with dev.tx() as db:
        dev.manager.submit(
            db,
            TaskCreateRequested(
                project_id=project_id,
                task_type="build",
                title="Project review: refactor and pitfalls",
                description="Review, refactor, add pitfalls.",
                closing=True,
            ),
            project_id=project_id,
        )
    dev.drive()
    return dev.closing_task(project_id)


def retire(dev):
    with dev.tx() as db:
        retire_closing_review(dev.manager, db)
    dev.drive()


def old_validate_gate(dev, monkeypatch, project_id):
    """Hold a Project `validate` Step at `accept_project`, as an old Project has."""
    manifest = dev.manager.manifest
    monkeypatch.setattr(
        manifest, "project_steps", [*manifest.project_steps, "validate"]
    )
    monkeypatch.setattr(
        manifest, "project_gates", {**manifest.project_gates, "validate": GATE}
    )
    with dev.tx() as db:
        dev.manager.start_step(db, "validate", project_id, None, StepInput())
    dev.drive()
    step = dev.latest_project_step(project_id)
    dev.finish_step(step.id, validate_done("pass"))
    with dev.tx() as db:
        dev.manager.submit(
            db,
            StepAcceptRequested(step_id=step.id, summary="Validated"),
            project_id=project_id,
            step_id=step.id,
        )
    dev.drive()
    return step


def test_an_open_closing_task_is_abandoned_and_the_project_reviews(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)
    closing = old_closing_task(dev, project_id)
    dev.complete_task(one.id)
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()
    assert review_steps(dev, project_id) == []

    retire(dev)

    assert dev.task(closing.id).state == "abandoned"
    (request,) = dev.payloads("TaskAbandonRequested")
    assert request.reason == "Replaced by the Project review"
    assert [t.state for t in dev.tasks(project_id)] == ["done", "abandoned"]
    (step,) = review_steps(dev, project_id)
    assert step.state == "pending"


def test_a_held_project_validate_gate_is_withdrawn_with_a_reason(dev, monkeypatch):
    project_id = dev.project_at_review()
    step = old_validate_gate(dev, monkeypatch, project_id)
    (held_row, _, request) = dev.last_request("StepAcceptRequested")
    assert (held_row.step_id, request.state) == (step.id, "held")
    assert dev.notes(state="open", kind="review", project_id=project_id) == []

    retire(dev)

    assert dev.request(held_row.id).state == "withdrawn"
    (withdrawn,) = dev.payloads("RequestWithdrawRequested")
    assert withdrawn.request_id == held_row.id
    assert withdrawn.reason == "Replaced by the Project review"
    assert dev.project(project_id).state == "active"


def test_a_done_closing_task_and_old_validate_steps_stay_as_history(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)
    dev.complete_task(one.id)
    dev.finish_step(dev.latest_project_step(project_id).id, review_done())
    dev.drive()
    approve(dev, project_id)
    closing = old_closing_task(dev, project_id)
    dev.complete_task(closing.id)

    retire(dev)

    assert dev.task(closing.id).state == "done"
    assert dev.payloads("TaskAbandonRequested") == []
    assert dev.payloads("RequestWithdrawRequested") == []


def test_retiring_twice_changes_nothing(dev):
    project_id = dev.project_with_tasks("One")
    old_closing_task(dev, project_id)
    retire(dev)
    last = dev.last_fact_id()

    retire(dev)

    assert dev.last_fact_id() == last
