"""The Project validate Step and its gate, `accept_project`."""

from manager_support import (
    FULL_CHECK,
    create_ops,
    finding,
    needs_input,
    plan_done,
    report,
    validate_done,
)

from core.work import ProjectAbandonRequested
from development.manager.notes import (
    beyond_flag_note,
    info_note,
    steer_flag_note,
)
from development.outcomes import Flag, ValidateOutcome
from development.steps import StepInput

GATE = "accept_project"


def validating(dev):
    """A Project whose Tasks are all closed; return its id and pending Step."""
    project_id = dev.project_at_validate()
    return project_id, dev.latest_project_step(project_id)


def held_at_gate(dev, outcome=None):
    project_id, step = validating(dev)
    dev.finish_step(step.id, outcome or validate_done("pass"))
    dev.drive()
    return project_id, step


def accepts(dev):
    """The Requests that accept a Project validate Step."""
    return [p for p in dev.payloads("StepAcceptRequested") if p.gate_name == GATE]


def validate_steps(dev, project_id):
    return [s for s in dev.project_steps(project_id) if s.kind == "validate"]


def flagged_pass(*, steer=False):
    flag = Flag(what="A thing.", why="It matters.", suggestion="Do it.", steer=steer)
    return ValidateOutcome(
        status="done",
        summary="Validated: pass",
        verdict="pass",
        report=report(),
        check=FULL_CHECK,
        flags=[flag],
    )


# The trigger


def test_the_last_task_closing_starts_project_validate_not_completion(dev):
    project_id, step = validating(dev)

    assert (step.kind, step.state) == ("validate", "pending")
    assert StepInput.from_json(step.input) == StepInput()
    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.project(project_id).state == "active"


def test_no_validate_starts_while_a_task_is_open(dev):
    project_id = dev.project_with_tasks("One")

    assert validate_steps(dev, project_id) == []


def test_pumping_twice_starts_one_validate_step(dev):
    project_id, _ = validating(dev)

    for _ in range(2):
        with dev.tx() as db:
            dev.manager.pump(db, project_id)
        dev.drive()

    assert len(validate_steps(dev, project_id)) == 1


def test_an_abandoned_project_starts_no_validate_step(dev):
    project_id = dev.project_at_closing_task()
    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="No"))
    dev.drive()

    assert validate_steps(dev, project_id) == []


# The gate


def test_a_pass_is_held_at_accept_project_with_a_review_note(dev):
    project_id, step = held_at_gate(
        dev, validate_done("pass").model_copy(update={"deferred": [finding("Later")]})
    )

    _, accept, request = dev.last_request("StepAcceptRequested")
    assert (accept.gate_name, request.state, accept.step_id) == (GATE, "held", step.id)
    note = dev.open_note(kind="review", project_id=project_id)
    assert note.title == "Project validate: Add widgets"
    assert "**Verdict:** pass" in note.body_md
    assert "Validated: pass" in note.body_md
    assert "`platform/check` exited 0: 9 passed" in note.body_md
    assert "**Deferred**" in note.body_md
    assert "Later" in note.body_md
    assert "Links" not in note.body_md
    assert note.envelope["task"] is None
    assert note.envelope["stage"] == "validate"
    assert note.responses[0]["starts"] == "the Project is marked done"
    assert [r["id"] for r in note.responses] == [
        "approve",
        "request_changes",
        "abandon_project",
    ]
    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.payloads("TaskBlockRequested") == []


def test_approving_ends_the_project_once_and_tells_the_owner(dev):
    project_id, _ = held_at_gate(dev)

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()

    assert dev.project(project_id).state == "done"
    assert len(dev.payloads("ProjectCompleteRequested")) == 1
    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "Project complete: Add widgets" in titles
    assert len(validate_steps(dev, project_id)) == 1


def test_requesting_changes_validates_again_with_the_feedback(dev):
    project_id, _ = held_at_gate(dev)

    note = dev.open_note(kind="review", project_id=project_id)
    dev.answer(note.id, "request_changes", "Look at the docs again")
    dev.drive()

    _, second = validate_steps(dev, project_id)
    assert second.state == "pending"
    assert StepInput.from_json(second.input).feedback == "Look at the docs again"
    dev.finish_step(second.id, validate_done("pass"))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    assert dev.project(project_id).state == "done"
    assert len(dev.payloads("ProjectCompleteRequested")) == 1


def test_abandoning_the_project_at_the_gate_works(dev):
    project_id, _ = held_at_gate(dev)

    note = dev.open_note(kind="review", project_id=project_id)
    dev.answer(note.id, "abandon_project")
    dev.drive()

    assert dev.project(project_id).state == "abandoned"
    assert dev.payloads("ProjectCompleteRequested") == []
    assert dev.notes(state="open", kind="review") == []


def test_at_act_and_report_the_project_completes_at_once(dev):
    dev.set_level(GATE, "act_and_report")
    project_id, step = validating(dev)

    dev.finish_step(step.id, validate_done("pass"))
    dev.drive()

    assert dev.project(project_id).state == "done"
    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "Project validated: Add widgets" in titles
    assert "Project complete: Add widgets" in titles


def test_a_failed_validate_step_reruns(dev):
    project_id, step = validating(dev)

    dev.fail_step(step.id)
    dev.drive()

    assert len(validate_steps(dev, project_id)) == 2


def test_an_interrupted_validate_step_reruns(dev):
    project_id, step = validating(dev)

    dev.interrupt_step(step.id)
    dev.drive()

    assert len(validate_steps(dev, project_id)) == 2


def test_needs_input_raises_the_question_note(dev):
    project_id, step = validating(dev)

    dev.finish_step(step.id, needs_input("Which branch?", ValidateOutcome))
    dev.drive()
    dev.manage(project_id, "none", "Only the owner knows.")

    note = dev.open_note(kind="question", project_id=project_id)
    assert "Which branch?" in note.body_md
    assert accepts(dev) == []


def test_a_result_after_the_project_was_abandoned_is_ignored(dev):
    project_id, step = validating(dev)
    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="No"))
    dev.drive()

    dev.finish_step(step.id, validate_done("pass"))
    dev.drive()

    assert accepts(dev) == []


# A failing verdict


def test_a_fail_starts_a_plan_step_that_fixes_each_finding(dev):
    project_id, step = validating(dev)

    dev.finish_step(step.id, validate_done("fail", ["Gap A", "Gap B"]))
    dev.drive()

    plan = dev.latest_project_step(project_id)
    assert (plan.kind, plan.state) == ("plan", "pending")
    inp = StepInput.from_json(plan.input)
    assert [f.problem for f in inp.findings] == ["Gap A", "Gap B"]
    assert (inp.owner_asked, inp.validate_step_id) == (True, step.id)
    assert "fixed by a Task" in (inp.owner_text or "")
    assert accepts(dev) == []


def test_a_failed_validate_plans_tasks_that_run_and_validate_runs_again(dev):
    project_id, step = validating(dev)
    dev.finish_step(step.id, validate_done("fail", ["Gap"]))
    dev.drive()

    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Fix"))
    )
    dev.drive()
    _, _, request = dev.last_request("ProjectPlanChangeRequested")
    assert (request.gate, request.state) == ("change_project_plan", "held")
    assert len(validate_steps(dev, project_id)) == 1

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    assert dev.steps(task_id=fix.id)[0].kind == "design"
    assert len(validate_steps(dev, project_id)) == 1

    dev.owner_abandons_task(fix.id)

    assert len(validate_steps(dev, project_id)) == 2
    assert dev.latest_project_step(project_id).state == "pending"


def test_a_fail_whose_plan_finds_no_task_goes_to_the_owner(dev):
    project_id, step = validating(dev)
    dev.finish_step(step.id, validate_done("fail", ["Gap"]))
    dev.drive()

    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    _, accept, request = dev.last_request("StepAcceptRequested")
    assert (accept.step_id, request.state) == (step.id, "held")
    note = dev.open_note(kind="review", project_id=project_id)
    assert "**Verdict:** fail" in note.body_md
    assert "**Findings**" in note.body_md
    assert "Gap" in note.body_md
    assert dev.notes(kind="info", project_id=project_id) == []
    dev.answer(note.id, "approve")
    dev.drive()
    assert dev.project(project_id).state == "done"


def test_a_declined_plan_change_starts_no_second_validate_step(dev):
    project_id, step = validating(dev)
    dev.finish_step(step.id, validate_done("fail", ["Gap"]))
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Fix"))
    )
    dev.drive()

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "decline")
    dev.drive()

    # The stalled Project is asked about, once: it does not validate by itself.
    assert len(validate_steps(dev, project_id)) == 1
    assert dev.project(project_id).state == "active"
    (pending,) = [s for s in dev.project_steps(project_id) if s.state == "pending"]
    assert (pending.kind, StepInput.from_json(pending.input).fork) == ("manage", "idle")


def test_a_plan_step_without_findings_keeps_the_no_change_note(dev):
    project_id = dev.project_with_tasks("One")
    dev.raise_note("Anything to change?", project_id=project_id)
    dev.drive()
    dev.manage_approved(project_id, "plan", "Check the plan.")

    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert "No plan change: Add widgets" in titles


# Flags


def beyond_flag(dev, project_id):
    """Raise a beyond flag on the Project's latest Step, as a Task's would be."""
    step = dev.latest_project_step(project_id)

    flag = Flag(what="A thing.", why="It matters.", suggestion="Do it.")
    with dev.tx() as db:
        dev.manager.note(db, beyond_flag_note(db.get_one(type(step), step.id), flag))
    dev.drive()
    return dev.open_note(kind="info", project_id=project_id)


def test_an_open_flag_holds_the_validate_step_until_answered(dev):
    project_id = dev.project_at_closing_task()
    flag = beyond_flag(dev, project_id)
    closing = dev.closing_task(project_id)

    dev.owner_abandons_task(closing.id)
    assert validate_steps(dev, project_id) == []

    dev.answer(flag.id, "dismiss")
    dev.drive()

    assert len(validate_steps(dev, project_id)) == 1


def test_a_steer_flag_holds_it_too(dev):
    project_id = dev.project_at_closing_task()
    closing = dev.closing_task(project_id)
    step = dev.latest_project_step(project_id)

    with dev.tx() as db:
        flag = Flag(what="A.", why="B.", suggestion="C.", steer=True)
        dev.manager.note(db, steer_flag_note(db.get_one(type(step), step.id), flag))
    dev.drive()
    dev.owner_abandons_task(closing.id)
    assert validate_steps(dev, project_id) == []

    dev.answer(dev.open_note(kind="question", project_id=project_id).id, "acknowledge")
    dev.drive()

    assert len(validate_steps(dev, project_id)) == 1


def test_a_merged_info_note_does_not_hold_it(dev):
    project_id = dev.project_at_closing_task()
    with dev.tx() as db:
        dev.manager.note(db, info_note("Merged: X", "done", project_id=project_id))
    dev.drive()

    dev.owner_abandons_task(dev.closing_task(project_id).id)

    assert len(validate_steps(dev, project_id)) == 1


def test_a_pass_with_its_own_flag_waits_until_the_flag_is_answered(dev):
    project_id, step = validating(dev)

    dev.finish_step(step.id, flagged_pass())
    dev.drive()
    dev.manage(project_id, "none", "Nothing follows from it.")

    assert accepts(dev) == []
    (flag,) = [
        n
        for n in dev.notes(state="open", kind="info", project_id=project_id)
        if n.title.startswith("Flag:")
    ]
    dev.answer(flag.id, "dismiss")
    dev.drive()

    _, accept, request = dev.last_request("StepAcceptRequested")
    assert (accept.step_id, request.state) == (step.id, "held")
    assert len(validate_steps(dev, project_id)) == 1


def test_accepting_a_flag_plans_first_and_validate_follows_the_plan(dev):
    project_id, step = validating(dev)
    dev.finish_step(step.id, flagged_pass())
    dev.drive()
    dev.manage(project_id, "none", "Nothing follows from it.")

    (flag,) = [
        n
        for n in dev.notes(state="open", kind="info", project_id=project_id)
        if n.title.startswith("Flag:")
    ]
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
    assert len(validate_steps(dev, project_id)) == 1
