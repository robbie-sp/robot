"""The Project design Step and its gate, `accept_project_design`."""

from manager_support import DEFAULT_TEXT, needs_input, plan_done, task_plan_done

from core.work import ProjectAbandoned
from development.manager import projects
from development.steps import StepInput

GATE = "accept_project_design"


def design_request(dev):
    return dev.last_request("StepAcceptRequested")


def revisit_design(dev, project_id):
    """Start another design Step of the Project and finish it."""
    with dev.tx() as db:
        projects.start_project_design(dev.manager, db, project_id, StepInput())
    dev.drive()
    dev.finish_step(dev.latest_project_step(project_id).id, task_plan_done())
    dev.drive()


def test_a_done_design_step_is_held_at_its_gate_with_a_review_note(dev):
    project_id = dev.project_at_design_gate()

    _, accept, request = design_request(dev)
    assert (accept.gate_name, request.state) == (GATE, "held")
    assert dev.step(accept.step_id).state == "held"
    note = dev.open_note(kind="review", project_id=project_id)
    assert note.title == "Project design: Add widgets"
    assert "Task plan summary" in note.body_md
    assert "## One" in note.body_md
    assert "Links" not in note.body_md
    assert note.why.startswith("Project design")
    assert [r["id"] for r in note.responses] == [
        "approve",
        "request_changes",
        "abandon_project",
    ]
    assert note.request_id == request.id


def test_no_task_starts_while_the_design_is_unaccepted(dev):
    project_id = dev.project_at_design_gate()

    closing = dev.closing_task(project_id)
    assert closing.state == "ready"
    assert [s for s in dev.steps(project_id=project_id) if s.task_id is not None] == []
    assert dev.payloads("TaskBlockRequested") == []


def test_approving_a_first_design_starts_a_breakdown(dev):
    project_id = dev.project_at_design_gate()

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()

    design, plan = dev.project_steps(project_id)
    assert (design.kind, plan.kind, plan.state) == ("design", "plan", "pending")
    assert StepInput.from_json(plan.input) == StepInput(
        owner_text=DEFAULT_TEXT, breakdown=True
    )
    assert dev.closing_task(project_id).state == "ready"
    assert dev.notes(state="open", kind="review") == []


def test_approving_a_changed_design_starts_a_revisit_that_may_change_nothing(dev):
    project_id = dev.project_with_tasks("One")
    revisit_design(dev, project_id)
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()

    plan = dev.latest_project_step(project_id)
    assert plan.kind == "plan"
    inp = StepInput.from_json(plan.input)
    assert (inp.breakdown, inp.owner_asked) == (False, True)
    assert "version 2" in (inp.owner_text or "")

    dev.finish_step(plan.id, plan_done(summary="Still follows"))
    dev.drive()
    (info,) = dev.notes(state="open", kind="info", project_id=project_id)
    assert info.title == "No plan change: Add widgets"
    assert info.body_md == "Still follows"


def test_a_task_steps_acceptance_starts_no_project_step(dev):
    task_id = dev.task_at_task_plan_gate()
    project_id = dev.task(task_id).project_id
    before = len(dev.project_steps(project_id))
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    assert len(dev.project_steps(project_id)) == before


def test_request_changes_repeats_the_design_step_with_the_feedback(dev):
    project_id = dev.project_at_design_gate()
    first = dev.latest_project_step(project_id)

    dev.answer(
        dev.open_note(kind="review", project_id=project_id).id,
        "request_changes",
        "Say more about X",
    )
    dev.drive()

    second = dev.latest_project_step(project_id)
    assert (second.id != first.id, second.kind, second.state) == (
        True,
        "design",
        "pending",
    )
    assert StepInput.from_json(second.input).feedback == "Say more about X"
    assert dev.notes(state="open", kind="review") == []
    dev.finish_step(second.id, task_plan_done())
    dev.drive()
    assert dev.open_note(kind="review", project_id=project_id).title == (
        "Project design: Add widgets"
    )


def test_abandon_project_at_the_design_gate(dev):
    project_id = dev.project_at_design_gate()

    note = dev.open_note(kind="review", project_id=project_id)
    dev.answer(note.id, "abandon_project")
    dev.drive()

    assert dev.project(project_id).state == "abandoned"
    assert dev.payloads("ProjectAbandoned") == [
        ProjectAbandoned(project_id=project_id, reason="Owner abandoned the Project")
    ]
    assert [s.kind for s in dev.project_steps(project_id)] == ["design"]
    assert dev.notes(state="open", kind="review") == []


def test_at_act_and_report_the_plan_step_starts_at_once_and_the_owner_is_told(dev):
    dev.set_level(GATE, "act_and_report")
    project_id = dev.project_designing()

    dev.finish_step(dev.latest_project_step(project_id).id, task_plan_done())
    dev.drive()

    assert [s.kind for s in dev.project_steps(project_id)] == ["design", "plan"]
    (info,) = dev.notes(state="open", kind="info", project_id=project_id)
    assert info.title == "Project design accepted: Add widgets"
    assert dev.notes(kind="review") == []


def test_a_design_step_that_needs_input_asks_the_owner(dev):
    project_id = dev.project_designing()
    dev.finish_step(dev.latest_project_step(project_id).id, needs_input("Which repo?"))
    dev.drive()
    dev.manage(project_id, "none", "Only the owner knows.")
    note = dev.open_note(kind="question", project_id=project_id)
    assert "Which repo?" in note.body_md
    assert dev.payloads("StepAcceptRequested") == []
