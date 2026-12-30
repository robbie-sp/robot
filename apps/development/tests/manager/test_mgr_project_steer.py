"""The owner's reply to a steer flag of a Project Step reaches one later Step."""

from manager_support import create_ops, plan_done, task_plan_done, validate_done

from core.history import FactContext
from core.work import StepStartRequested
from development.manager import projects
from development.outcomes import Flag
from development.steps import StepInput

REPLY = "Use the queue we have."
SECOND = "Keep the old name."


def steer(what):
    return Flag(what=what, why="Two readings.", suggestion="Ask.", steer=True)


def design_flagging(dev, *whats):
    """A Project held at its design gate, its design Step having raised flags.

    Return the Project id and the open flag Notes' ids, in order.
    """
    project_id = dev.project_designing()
    flags = [steer(what) for what in whats or ("Which queue?",)]
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        task_plan_done().model_copy(update={"flags": flags}),
    )
    dev.drive()
    notes = dev.notes(state="open", kind="question", project_id=project_id)
    return project_id, [note.id for note in notes]


def reply(dev, note_id, text=REPLY):
    dev.answer(note_id, "guidance", text)
    dev.drive()


def approve_design(dev, project_id):
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()


def start_plan(dev, project_id):
    with dev.tx() as db:
        projects.start_project_plan(dev.manager, db, project_id)


def latest_steer(dev, project_id, kind="plan"):
    """The owner steer in the input of the Project's latest `kind` Step."""
    step = [s for s in dev.project_steps(project_id) if s.kind == kind][-1]
    return StepInput.from_json(step.input).owner_steer


def latest_replies(dev, project_id, kind="plan"):
    """The owner's words in each entry of `latest_steer`, without their flags."""
    return [
        entry.split("\n")[0].removeprefix("The owner's reply: ")
        for entry in latest_steer(dev, project_id, kind)
    ]


def test_a_reply_arrives_with_the_flag_it_answers(dev):
    project_id, (flag,) = design_flagging(dev, "Which queue? Two would do.")
    reply(dev, flag, "Not that one.")
    approve_design(dev, project_id)

    # The flag is whole, and the Note's last line on its buttons is not in it.
    (entry,) = latest_steer(dev, project_id)
    assert entry == (
        "The owner's reply: Not that one.\n\n"
        "The flag it answers, in a Step's words:\n\n"
        "  Raised by the Project's design Step.\n\n"
        "  Which queue? Two would do.\n\n"
        "  **Why it matters**\n\n"
        "  Two readings.\n\n"
        "  **Suggestion**\n\n"
        "  Ask."
    )


def test_a_reply_reaches_the_plan_step_after_it(dev):
    project_id, (flag,) = design_flagging(dev)
    reply(dev, flag)
    approve_design(dev, project_id)

    assert latest_replies(dev, project_id) == [REPLY]


def test_a_reply_reaches_the_design_step_after_it_and_not_the_plan_that_follows(dev):
    project_id, (flag,) = design_flagging(dev)
    reply(dev, flag)
    with dev.tx() as db:
        projects.start_project_design(dev.manager, db, project_id, StepInput())
    start_plan(dev, project_id)

    assert latest_replies(dev, project_id, "design") == [REPLY]
    assert latest_replies(dev, project_id) == []


def test_a_reply_is_not_delivered_to_a_second_plan_step(dev):
    project_id, (flag,) = design_flagging(dev)
    reply(dev, flag)
    approve_design(dev, project_id)
    start_plan(dev, project_id)

    assert latest_replies(dev, project_id) == []


def test_a_reply_older_than_a_step_that_did_not_get_it_is_not_delivered(dev):
    project_id, (flag,) = design_flagging(dev)
    reply(dev, flag)
    # A plan Step stored without the reply, as Steps before this delivery were.
    with dev.tx() as db:
        dev.services.router.submit(
            db,
            StepStartRequested(
                kind="plan",
                project_id=project_id,
                task_id=None,
                input=StepInput().to_json(),
            ),
            FactContext(
                principal=dev.manager.name, app="development", project_id=project_id
            ),
        )
    start_plan(dev, project_id)

    assert latest_replies(dev, project_id) == []


def test_acknowledging_the_flag_delivers_nothing(dev):
    project_id, (flag,) = design_flagging(dev)
    dev.answer(flag, "acknowledge")
    dev.drive()
    approve_design(dev, project_id)

    assert latest_replies(dev, project_id) == []


def test_replies_are_delivered_in_the_order_the_owner_gave_them(dev):
    project_id, (first, second) = design_flagging(dev, "Which queue?", "Which name?")
    reply(dev, second, SECOND)
    reply(dev, first, REPLY)
    approve_design(dev, project_id)

    assert latest_replies(dev, project_id) == [SECOND, REPLY]


def test_a_reply_about_one_project_is_not_delivered_to_another(dev):
    _, (flag,) = design_flagging(dev)
    other_id, _ = design_flagging(dev)
    reply(dev, flag)
    approve_design(dev, other_id)

    assert latest_replies(dev, other_id) == []


def test_another_projects_step_does_not_use_up_a_reply(dev):
    project_id, (flag,) = design_flagging(dev)
    other_id, _ = design_flagging(dev)
    reply(dev, flag)
    approve_design(dev, other_id)
    approve_design(dev, project_id)

    assert latest_replies(dev, project_id) == [REPLY]


def test_a_retried_step_keeps_its_reply_and_gains_the_ones_since(dev):
    project_id, (first, second) = design_flagging(dev, "Which queue?", "Which name?")
    reply(dev, first, REPLY)
    approve_design(dev, project_id)
    plan = dev.latest_project_step(project_id)
    reply(dev, second, SECOND)
    dev.fail_step(plan.id)
    dev.drive()

    assert dev.latest_project_step(project_id).id != plan.id
    assert latest_replies(dev, project_id) == [REPLY, SECOND]


def test_a_reply_starts_no_step_and_a_manage_step_does_not_use_it_up(dev):
    project_id, (flag,) = design_flagging(dev)
    before = len(dev.project_steps(project_id))
    reply(dev, flag)
    assert len(dev.project_steps(project_id)) == before

    dev.raise_note("What is next?", project_id=project_id)
    dev.drive()
    assert dev.latest_project_step(project_id).kind == "manage"
    assert latest_replies(dev, project_id, "manage") == []
    approve_design(dev, project_id)

    assert latest_replies(dev, project_id) == [REPLY]


def test_a_task_step_neither_gets_a_project_reply_nor_uses_it_up(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        plan_done(create_ops("One")).model_copy(update={"flags": [steer("Which?")]}),
    )
    dev.drive()
    reply(dev, dev.open_note(kind="question", project_id=project_id).id)
    dev.manage(project_id, "none")
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    (task,) = dev.build_tasks(project_id)
    task_step = dev.latest_step(task.id)
    start_plan(dev, project_id)

    assert task_step.kind == "design"
    assert StepInput.from_json(task_step.input).owner_steer == []
    assert latest_replies(dev, project_id) == [REPLY]


def test_a_reply_to_a_tasks_flag_goes_to_its_task_and_no_project_step(dev):
    task_id, _number = dev.task_validating()
    project_id = dev.task(task_id).project_id
    flagged = validate_done("pass").model_copy(update={"flags": [steer("Which?")]})
    dev.finish_step(dev.latest_step(task_id).id, flagged)
    dev.drive()
    reply(dev, dev.open_note(kind="question", task_id=task_id).id)
    start_plan(dev, project_id)

    assert latest_replies(dev, project_id) == []


def test_another_answer_about_the_project_is_not_a_reply_to_a_flag(dev):
    project_id = dev.new_project()
    plan = dev.latest_project_step(project_id)
    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()
    failed = dev.open_note(kind="decide", project_id=project_id)
    reply(dev, failed.id, "Try the small one.")

    rerun = dev.latest_project_step(project_id)
    assert rerun.id > plan.id
    assert StepInput.from_json(rerun.input).guidance == "Try the small one."
    assert latest_replies(dev, project_id) == []
