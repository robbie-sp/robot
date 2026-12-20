from manager_support import (
    DEFAULT_TEXT,
    REPO,
    create_ops,
    needs_input,
    plan_done,
    task_plan_done,
)

from core.work import ProjectAbandonRequested, ProjectPlanChangeRequested
from development.manager.projects import flag_response
from development.outcomes import ProjectPlanOutcome
from development.steps import QA, StepInput


def test_owner_note_creates_project_and_design_step(dev):
    note_id = dev.raise_note(DEFAULT_TEXT, repo=REPO)
    dev.drive()

    (project,) = [dev.project(p.project_id) for p in dev.payloads("ProjectCreated")]
    assert (project.title, project.goal, project.app) == (
        "Add widgets",
        DEFAULT_TEXT,
        "development",
    )
    dev_project = dev.dev_project(project.id)
    assert (dev_project.repo, dev_project.base_branch, dev_project.slug) == (
        REPO,
        "main",
        "add-widgets",
    )
    (step,) = dev.project_steps(project.id)
    assert (step.kind, step.state) == ("design", "pending")
    assert StepInput.from_json(step.input) == StepInput(owner_text=DEFAULT_TEXT)
    note = dev.note(note_id)
    assert (note.state, note.link) == ("cleared", f"#/projects/{project.id}")
    (create,) = dev.payloads("ProjectCreateRequested")
    assert create.owner_note_id == note_id
    assert create.subject == {
        "repo": REPO,
        "base_branch": "main",
        "slug": "add-widgets",
    }


def test_owner_note_creates_project_closing_task_then_plan(dev):
    dev.raise_note(DEFAULT_TEXT, repo=REPO)
    dev.drive()

    requests = [
        row
        for row, _ in dev.facts(
            "ProjectCreateRequested", "TaskCreateRequested", "StepStartRequested"
        )
    ]
    assert [(r.type, r.principal) for r in requests] == [
        ("ProjectCreateRequested", "manager:development"),
        ("TaskCreateRequested", "manager:development"),
        ("StepStartRequested", "manager:development"),
    ]
    project_id = requests[0].id
    assert (requests[1].project_id, requests[2].project_id) == (project_id,) * 2
    assert requests[2].task_id is None
    cleanup = dev.closing_task(project_id)
    assert (cleanup.position, cleanup.state) == (1, "ready")
    assert cleanup.title == "Project review: refactor and pitfalls"
    assert cleanup.description == (
        "Review everything this Project changed, with every lens and the deep "
        "checks; refactor what the review finds; add the pitfall entries it "
        "proposes."
    )


def test_owner_note_title_truncated_and_slug_made_unique(dev):
    long_line = "Widgets " * 15
    dev.raise_note(f"{long_line}\nmore", repo=REPO)
    dev.raise_note(f"{long_line}\nagain", repo=REPO)
    dev.raise_note(f"{long_line}\nthird", repo=REPO)
    dev.drive()

    created = [p.project_id for p in dev.payloads("ProjectCreated")]
    assert all(dev.project(p).title == long_line[:80].strip() for p in created)
    slugs = [dev.dev_project(p).slug for p in created]
    assert slugs == [slugs[0], f"{slugs[0]}-2", f"{slugs[0]}-3"]


def test_owner_note_without_latin_title_gets_a_fallback_slug(dev):
    note_id = dev.raise_note("ウィジェットを追加\nDetails.", repo=REPO)
    dev.drive()

    (project,) = dev.payloads("ProjectCreated")
    assert dev.dev_project(project.project_id).slug == f"project-{note_id}"


def test_owner_note_about_project_asks_the_manager(dev):
    project_id = dev.project_with_tasks("One")

    note_id = dev.raise_note("Also add gadgets", project_id=project_id)
    dev.drive()

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("manage", "pending")
    inp = StepInput.from_json(step.input)
    assert (inp.fork, inp.scope_task_id) == ("owner_note", None)
    note = dev.note(note_id)
    assert (note.state, note.link) == ("cleared", f"#/projects/{project_id}")


def test_the_managers_plan_move_starts_a_plan_step_only_after_do_it(dev):
    project_id = dev.project_with_tasks("One")
    dev.raise_note("Also add gadgets", project_id=project_id)
    dev.drive()

    dev.manage(project_id, "plan", "A Task for gadgets.", guidance="Add Task Two")

    assert dev.latest_project_step(project_id).kind == "manage"
    note = dev.open_note(kind="decide", project_id=project_id)
    assert note.body_md.startswith("A Task for gadgets.")
    dev.answer(note.id, "do_it")
    dev.drive()

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("plan", "pending")
    assert StepInput.from_json(step.input) == StepInput(
        owner_text="Also add gadgets", guidance="Add Task Two", owner_asked=True
    )


def test_project_plan_needs_input_steer(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)

    dev.finish_step(step.id, needs_input("Which repo dir?", ProjectPlanOutcome))
    dev.drive()
    assert dev.latest_project_step(project_id).kind == "manage"
    dev.manage(project_id, "none", "Only the owner knows.")

    note = dev.open_note(kind="question", project_id=project_id)
    assert note.provenance["step_id"] == str(step.id)
    assert "Which repo dir?" in note.body_md
    assert [r["id"] for r in note.responses] == ["answer"]
    assert note.task_id is None
    assert dev.payloads("TaskBlockRequested") == []


def test_project_plan_needs_input_answer(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)
    dev.finish_step(step.id, needs_input("Which repo dir?", ProjectPlanOutcome))
    dev.drive()
    dev.manage(project_id, "none", "Only the owner knows.")

    dev.answer(dev.open_note(kind="question").id, "answer", "platform/")
    dev.drive()

    rerun = dev.latest_project_step(project_id)
    assert (rerun.kind, rerun.state) == ("plan", "pending")
    assert rerun.id != step.id
    assert StepInput.from_json(rerun.input) == StepInput(
        owner_text=DEFAULT_TEXT,
        breakdown=True,
        qa=[QA(question="Which repo dir?", answer="platform/")],
    )


def test_empty_plan_change_info_only_if_asked(dev):
    project_id = dev.new_project()
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()
    assert dev.notes(kind="info") == []

    dev.raise_note("Anything to change?", project_id=project_id)
    dev.drive()
    dev.manage_approved(project_id, "plan", "Check the plan.")
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    (info,) = [n for n in dev.notes(kind="info") if n.title.startswith("No plan")]
    assert info.title.startswith("No plan change")
    assert [r["id"] for r in info.responses] == ["acknowledge"]
    assert dev.payloads("ProjectPlanChangeRequested") == []


def test_empty_breakdown_asks_the_owner_and_cleanup_waits(dev):
    project_id = dev.new_project()
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    note = dev.open_note(kind="decide", project_id=project_id)
    assert note.task_id is None
    assert note.title.startswith("Empty plan")
    assert [r["id"] for r in note.responses] == ["retry", "abandon_project"]
    assert dev.steps(task_id=dev.closing_task(project_id).id) == []

    dev.answer(note.id, "retry")
    dev.drive()

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("plan", "pending")
    assert StepInput.from_json(step.input).breakdown
    assert dev.steps(task_id=dev.closing_task(project_id).id) == []


def test_empty_breakdown_abandon_project(dev):
    project_id = dev.new_project()
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    dev.answer(
        dev.open_note(kind="decide", project_id=project_id).id, "abandon_project"
    )
    dev.drive()

    assert dev.project(project_id).state == "abandoned"


def test_plan_change_requested_and_held(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)

    dev.finish_step(step.id, plan_done(create_ops("One", "Two"), summary="Two tasks"))
    dev.drive()

    row, request, request_row = dev.last_request("ProjectPlanChangeRequested")
    assert isinstance(request, ProjectPlanChangeRequested)
    assert (request.project_id, request.step_id, request.breakdown) == (
        project_id,
        step.id,
        True,
    )
    assert (row.principal, row.app, row.step_id) == (
        "manager:development",
        "development",
        step.id,
    )
    assert (request_row.state, request_row.gate) == ("held", "change_project_plan")
    assert dev.step(step.id).state == "held"
    note = dev.open_note(kind="review", project_id=project_id)
    assert note.request_id == row.id
    assert note.title == "Plan for Add widgets"
    assert [r["id"] for r in note.responses] == [
        "approve",
        "request_changes",
        "abandon_project",
    ]
    assert "Two tasks" in note.body_md
    assert "+ One" in note.body_md
    assert dev.build_tasks(project_id) == []


def test_approved_breakdown_starts_first_task(dev):
    project_id = dev.project_with_tasks("One", "Two")

    one, two = dev.build_tasks(project_id)
    assert (one.title, one.state) == ("One", "active")
    assert two.state == "ready"
    step = dev.latest_step(one.id)
    assert (step.kind, step.state) == ("design", "pending")
    assert StepInput.from_json(step.input) == StepInput()
    assert dev.steps(task_id=two.id) == []


def test_decline_plan_keeps_plan(dev):
    project_id = dev.project_with_tasks("One")
    dev.raise_note("Add Two", project_id=project_id)
    dev.drive()
    dev.manage_approved(project_id, "plan", "Add a Task.")
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Two"))
    )
    dev.drive()
    note = dev.open_note(kind="review", project_id=project_id)
    assert [r["id"] for r in note.responses] == [
        "approve",
        "request_changes",
        "decline",
    ]
    before = dev.last_fact_id()

    dev.answer(note.id, "decline")
    dev.drive()

    assert [t.title for t in dev.build_tasks(project_id)] == ["One"]
    assert dev.request(note.request_id).state == "declined"
    manager_facts = [
        row
        for row, _ in dev.facts("StepStartRequested", "NoteRaiseRequested")
        if row.id > before
    ]
    assert manager_facts == []


def test_request_changes_reruns_step_with_feedback(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)
    dev.finish_step(step.id, plan_done(create_ops("One")))
    dev.drive()

    dev.answer(dev.open_note(kind="review").id, "request_changes", "Split it")
    dev.drive()

    rerun = dev.latest_project_step(project_id)
    assert rerun.id != step.id
    assert (rerun.kind, rerun.state) == ("plan", "pending")
    assert StepInput.from_json(rerun.input) == StepInput(
        owner_text=DEFAULT_TEXT, breakdown=True, feedback="Split it"
    )


def test_request_changes_on_task_plan_reruns_plan(dev):
    task_id = dev.task_at_task_plan_gate()
    held = dev.latest_step(task_id)

    dev.answer(
        dev.open_note(kind="review", task_id=task_id).id, "request_changes", "No"
    )
    dev.drive()

    assert dev.task(task_id).state == "active"
    rerun = dev.latest_step(task_id)
    assert rerun.id != held.id
    assert (rerun.kind, rerun.state) == ("plan", "pending")
    assert StepInput.from_json(rerun.input) == StepInput(feedback="No")


def test_abandon_project_response(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("One"))
    )
    dev.drive()

    dev.answer(dev.open_note(kind="review").id, "abandon_project")
    dev.drive()

    assert dev.project(project_id).state == "abandoned"
    (request,) = dev.payloads("ProjectAbandonRequested")
    assert isinstance(request, ProjectAbandonRequested)
    assert request.project_id == project_id


def test_project_abandoned_clears_notes(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    review = dev.open_note(kind="review", task_id=task.id)

    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="Not needed"))
    dev.drive()

    assert dev.notes(state="open", project_id=project_id) == []
    assert dev.note(review.id).state == "cleared"
    assert dev.request(review.request_id).state == "withdrawn"


def done_project(dev):
    """A Project whose Tasks are closed and whose validate the owner accepted."""
    project_id = dev.project_at_validate()
    dev.finish_project(project_id)
    assert dev.project(project_id).state == "done"
    return project_id


def test_a_note_on_a_done_project_starts_a_plan_step_and_is_cleared(dev):
    project_id = done_project(dev)

    note_id = dev.raise_note("One more thing", project_id=project_id)
    dev.drive()

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("plan", "pending")
    assert StepInput.from_json(step.input) == StepInput(
        owner_text="One more thing", owner_asked=True
    )
    note = dev.note(note_id)
    assert (note.state, note.link) == ("cleared", f"#/projects/{project_id}")
    assert dev.project(project_id).state == "done"


def test_only_a_plan_step_starts_on_a_done_project(dev):
    project_id = done_project(dev)
    before = len(dev.steps(project_id=project_id))

    with dev.tx() as db:
        dev.manager.start_step(db, "validate", project_id, None, StepInput())
    dev.drive()

    assert len(dev.steps(project_id=project_id)) == before


def test_no_change_on_a_done_project_tells_the_owner_and_stays_done(dev):
    project_id = done_project(dev)
    dev.raise_note("Anything to change?", project_id=project_id)
    dev.drive()

    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()

    assert dev.project(project_id).state == "done"
    assert any(n.title.startswith("No plan change") for n in dev.notes(kind="info"))
    assert dev.payloads("ProjectReopened") == []


def test_tasks_from_a_note_on_a_done_project_reopen_it_and_end_it_again(dev):
    project_id = done_project(dev)
    dev.raise_note("Add a fix", project_id=project_id)
    dev.drive()

    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("Fix"))
    )
    dev.drive()
    assert dev.project(project_id).state == "done"
    assert dev.payloads("ProjectReopened") == []

    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    assert dev.project(project_id).state == "active"
    (fix,) = [t for t in dev.build_tasks(project_id) if t.title == "Fix"]
    assert dev.steps(task_id=fix.id)[0].kind == "design"

    dev.owner_abandons_task(fix.id)
    dev.finish_project(project_id)

    assert dev.project(project_id).state == "done"
    assert len(dev.payloads("ProjectReopened")) == 1
    titles = [n.title for n in dev.notes(kind="info", project_id=project_id)]
    assert titles.count("Project complete: Add widgets") == 2


def test_a_failed_plan_step_on_a_done_project_leaves_it_done(dev):
    project_id = done_project(dev)
    dev.raise_note("Add a fix", project_id=project_id)
    dev.drive()

    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()

    assert dev.project(project_id).state == "done"
    assert dev.open_note(kind="decide", project_id=project_id) is not None


def test_a_flag_response_on_a_done_project_is_not_acted_on(dev):
    project_id = done_project(dev)
    steps = len(dev.steps(project_id=project_id))
    note = dev.note(dev.notes(project_id=project_id)[0].id)

    with dev.tx() as db:
        flag_response(dev.manager, db, note, "Please")

    assert len(dev.steps(project_id=project_id)) == steps
    assert any(n.title.startswith("Response not acted on") for n in dev.notes())
