"""A finding goes to the Manager, and the owner is asked once, if at all."""

from manager_support import (
    FULL_CHECK,
    execute_done,
    legacy_flag_note,
    manage_done,
    needs_input,
    plan_done,
    report,
    task_plan_done,
)

from core.work import StepRow, TaskAbandonRequested
from development.manager.notes import info_note
from development.outcomes import Flag, ValidateOutcome
from development.situation_text import roadmap, roadmap_for
from development.situations import offered
from development.steps import DevelopmentSessions, StepInput

FLAG = Flag(what="A thing.", why="It matters.", suggestion="Do it.")


def flagged_pass(*flags):
    return ValidateOutcome(
        check=FULL_CHECK,
        status="done",
        summary="Passed",
        verdict="pass",
        report=report(),
        flags=list(flags),
    )


def flagged(dev, *flags):
    """Finish a validate Step with `flags`; return its Project and Task ids."""
    task_id, _ = dev.task_validating()
    dev.finish_step(dev.latest_step(task_id).id, flagged_pass(*(flags or [FLAG])))
    dev.drive()
    return dev.task(task_id).project_id, task_id


def manager_notes(dev, project_id):
    """The open Notes about the Project's own work, not about a Task's merge."""
    return [
        n for n in dev.notes(state="open", project_id=project_id) if n.task_id is None
    ]


def prompt_of(dev, step_id, tmp_path):
    sessions = dev.services.apps["development"].runtime.sessions
    assert isinstance(sessions, DevelopmentSessions)
    with dev.tx() as db:
        step = db.get_one(StepRow, step_id)
        return sessions.spec(db, step, tmp_path, tmp_path / "out.json").prompt


def test_a_flag_goes_to_the_manager_and_not_to_the_owner(dev):
    project_id, _ = flagged(dev)

    assert manager_notes(dev, project_id) == []
    (step,) = dev.manage_steps(project_id)
    assert StepInput.from_json(step.input).situation == "flag"


def test_a_stopped_steps_flags_are_judged_apart_from_its_question(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    outcome = needs_input("Which module?").model_copy(update={"flags": [FLAG]})

    dev.finish_step(dev.latest_step(task.id).id, outcome)
    dev.drive()

    situations = [
        StepInput.from_json(s.input).situation for s in dev.manage_steps(project_id)
    ]
    assert sorted(map(str, situations)) == ["flag", "stop"]


def test_a_plan_move_on_a_flag_is_drafted_without_asking(dev):
    project_id, _ = flagged(dev)

    dev.manage(project_id, "plan", "An outcome fails.", guidance="Add a Task for it")

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("plan", "pending")
    inp = StepInput.from_json(step.input)
    # Nothing the owner wrote: the Manager's words stay the Manager's.
    assert (inp.owner_text, inp.guidance) == (None, "Add a Task for it")
    assert manager_notes(dev, project_id) == []


def draft_and_flag_again(dev, project_id):
    """Draft a plan on the latest flag; that plan Step raises another."""
    dev.manage(project_id, "plan", "An outcome fails.", guidance="Add the Task")
    again = plan_done(summary="Nothing to change").model_copy(update={"flags": [FLAG]})
    dev.finish_step(dev.latest_project_step(project_id).id, again)
    dev.drive()


def test_a_fourth_draft_since_the_owner_last_acted_is_asked_about(dev):
    project_id, _ = flagged(dev)
    for _ in range(3):
        draft_and_flag_again(dev, project_id)

    dev.manage(project_id, "plan", "Once more.")

    assert dev.latest_project_step(project_id).kind == "manage"
    (note,) = dev.notes(state="open", kind="decide", project_id=project_id)
    assert "manage_step_id" in note.provenance


def test_a_flag_that_needs_nothing_is_silent(dev):
    project_id, _ = flagged(dev)

    dev.manage(project_id, "none", "Already covered.")

    assert manager_notes(dev, project_id) == []


def test_a_roadmap_item_tells_the_owner_and_asks_nothing(dev):
    project_id, _ = flagged(dev)

    dev.manage(project_id, "none", "Outside.", roadmap=["Lock the port."])

    (note,) = manager_notes(dev, project_id)
    assert note.kind == "info"
    assert [r["label"] for r in note.responses] == ["Acknowledge"]
    assert "Lock the port." in note.body_md


def test_harm_happening_now_is_told(dev):
    project_id, _ = flagged(dev)

    dev.manage(project_id, "none", "Outside.", tell="A token is in the log.")

    (note,) = manager_notes(dev, project_id)
    assert (note.kind, "A token is in the log." in note.body_md) == ("info", True)


def test_the_next_execute_step_is_given_the_roadmap_items(dev, tmp_path):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    design = task_plan_done().model_copy(update={"flags": [FLAG]})
    dev.finish_step(dev.latest_step(task.id).id, design)
    dev.drive()
    dev.manage(project_id, "none", "Outside.", roadmap=["Lock the port."])
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()

    step = dev.latest_step(task.id)
    prompt = prompt_of(dev, step.id, tmp_path)

    assert step.kind == "execute"
    assert "## Roadmap items" in prompt
    assert "Lock the port." in prompt


def test_the_manager_sees_a_change_already_waiting_for_the_owner(dev, tmp_path):
    project_id, _ = flagged(dev)
    dev.manage(project_id, "plan", "An outcome fails.", guidance="Add the Task")
    dev.raise_note("Anything else?", project_id=project_id)
    dev.drive()

    prompt = prompt_of(dev, dev.latest_manage(project_id).id, tmp_path)

    assert "Already drafted or waiting for the owner" in prompt
    assert "a plan Step is pending: Add the Task" in prompt


def test_the_review_waits_for_the_manager_to_judge_the_last_flag(dev):
    project_id, task_id = flagged(dev)
    dev.complete_task(task_id)
    kinds = [s.kind for s in dev.project_steps(project_id)]
    assert "review" not in kinds

    dev.manage(project_id, "none", "Already covered.")

    assert dev.latest_project_step(project_id).kind == "review"


def test_a_move_on_a_task_still_asks(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, needs_input("Which module?"))
    dev.drive()

    dev.finish_step(
        dev.latest_manage(project_id).id, manage_done("plan", "The plan is wrong.")
    )
    dev.drive()

    assert dev.latest_project_step(project_id).kind == "manage"
    (note,) = dev.notes(state="open", kind="decide", task_id=task.id)
    assert "manage_step_id" in note.provenance


def to_execute(dev, project_id, *, flag_on_design=False):
    """Take the Project's first Task to its pending execute Step; return the Task."""
    task = dev.build_tasks(project_id)[0]
    design = task_plan_done()
    if flag_on_design:
        design = design.model_copy(update={"flags": [FLAG]})
    dev.finish_step(dev.latest_step(task.id).id, design)
    dev.drive()
    if flag_on_design:
        dev.manage(project_id, "none", "Outside.", roadmap=["Lock the port."])
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    return task


def items_of(dev, project_id):
    with dev.tx() as db:
        return roadmap(db, project_id)


def test_a_flag_in_a_done_project_is_told(dev):
    project_id = dev.project_at_review()
    dev.finish_project(project_id)
    dev.raise_note("One more thing", project_id=project_id)
    dev.drive()
    plan = plan_done().model_copy(update={"flags": [FLAG]})

    dev.finish_step(dev.latest_project_step(project_id).id, plan)
    dev.drive()

    assert any(FLAG.what in n.body_md for n in manager_notes(dev, project_id))


def test_the_owners_reply_to_an_old_flag_is_answered(dev):
    project_id = dev.project_with_tasks("One")
    step_id = dev.latest_project_step(project_id).id
    with dev.tx() as db:
        dev.manager.note(db, legacy_flag_note(db.get_one(StepRow, step_id), FLAG))
    dev.drive()
    (flag,) = manager_notes(dev, project_id)
    dev.answer(flag.id, "respond", "Is this needed?")
    dev.drive()

    dev.manage(project_id, "none", "No, it is covered.")

    (note,) = manager_notes(dev, project_id)
    assert "No, it is covered." in note.body_md


def test_a_draft_that_changes_nothing_says_so(dev):
    project_id, _ = flagged(dev)
    dev.manage(project_id, "plan", "An outcome fails.", guidance="Add a Task")

    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(summary="Already there")
    )
    dev.drive()

    (note,) = manager_notes(dev, project_id)
    assert (note.kind, "Already there" in note.body_md) == ("info", True)


def test_validate_is_not_told_of_items_its_execute_step_never_saw(dev):
    project_id = dev.project_with_tasks("One")
    task = to_execute(dev, project_id)
    number = dev.open_pr(task.id, {"docs/one.md": "one\n"})
    done = execute_done(number).model_copy(update={"flags": [FLAG]})
    dev.finish_step(dev.latest_step(task.id).id, done)
    dev.drive()
    dev.manage(project_id, "none", "Outside.", roadmap=["Lock the port."])
    step = dev.latest_step(task.id)

    assert step.kind == "validate"
    with dev.tx() as db:
        assert roadmap_for(db, db.get_one(StepRow, step.id)) == []
    assert items_of(dev, project_id) == ["Lock the port."]


def test_managers_own_flags_are_in_the_note(dev):
    project_id, _ = flagged(dev)
    outcome = manage_done("none", "Outside.").model_copy(update={"flags": [FLAG]})

    dev.finish_step(dev.latest_manage(project_id).id, outcome)
    dev.drive()

    (note,) = manager_notes(dev, project_id)
    assert FLAG.what in note.body_md


def test_harm_is_told_even_when_the_task_ended_first(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, needs_input("Which module?"))
    dev.drive()
    dev.owner(TaskAbandonRequested(task_id=task.id, reason="No"))
    dev.drive()
    (stop,) = [
        s
        for s in dev.manage_steps(project_id)
        if StepInput.from_json(s.input).situation == "stop"
    ]

    dev.finish_step(stop.id, manage_done("none", "Gone.", tell="A token leaked."))
    dev.drive()

    assert any("A token leaked." in n.body_md for n in manager_notes(dev, project_id))


def test_an_item_recorded_from_a_comment_reaches_the_roadmap(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_comment(t.repo, t.pr_number, "stranger", "add to the roadmap")
    dev.sweep()
    dev.drive()

    dev.manage(t.project_id, "none", "A comment.", roadmap=["Add logging."])

    assert items_of(dev, t.project_id) == ["Add logging."]


def test_an_execute_step_that_never_ran_delivers_nothing(dev):
    project_id = dev.project_with_tasks("One")
    task = to_execute(dev, project_id, flag_on_design=True)

    dev.complete_task(task.id)

    assert dev.latest_step(task.id).state == "pending"
    assert items_of(dev, project_id) == ["Lock the port."]


def test_another_projects_build_does_not_lose_roadmap_items(dev):
    first, _ = flagged(dev)
    second = dev.project_with_tasks("Two")
    task = to_execute(dev, second)
    number = dev.open_pr(task.id, {"docs/two.md": "two\n"})
    dev.finish_step(dev.latest_step(task.id).id, execute_done(number))
    dev.drive()
    dev.manage(first, "none", "Outside.", roadmap=["Lock the port."])

    dev.complete_task(task.id)

    assert items_of(dev, first) == ["Lock the port."]


def test_a_review_move_while_tasks_are_open_asks_nothing(dev):
    project_id, _ = flagged(dev)

    dev.manage(project_id, "review", "Looks done.")

    assert dev.latest_project_step(project_id).kind == "manage"
    (note,) = manager_notes(dev, project_id)
    assert note.kind == "info"


def test_a_flag_offers_no_answer():
    assert "answer" not in offered(None, "flag")


def test_a_managers_own_note_is_not_the_owners_words(dev):
    project_id = dev.project_with_tasks("One")
    with dev.tx() as db:
        dev.manager.note(db, info_note("Merged: X", "done", project_id=project_id))
    dev.drive()
    raised, _ = dev.facts("NoteRaised")[-1]
    with dev.tx() as db:
        dev.manager.ask(db, project_id, None, "idle", raised.id)
    dev.drive()

    dev.manage(project_id, "design", "The design is wrong.")

    step = dev.latest_project_step(project_id)
    assert step.kind == "design"
    assert StepInput.from_json(step.input).owner_text is None
