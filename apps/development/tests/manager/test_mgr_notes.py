import re

import pytest
from manager_support import FULL_CHECK, REPO, execute_done, finding, report

from core.inbox import NoteRequest, reject_bare_task_number
from core.inbox.templates import check_template
from core.tools.github import PrMergeRequested, RemoteCheck
from core.work import (
    PlanChange,
    ProjectPauseRequested,
    ProjectPlanChangeRequested,
    ProjectRow,
    StepAcceptRequested,
    StepRow,
    TaskRow,
)
from development.manager import notes
from development.manager.moves import FORK_RESPONSES
from development.manager.plan_render import render_plan_change
from development.manager.tasks import owner_direction, owner_steer
from development.models import DevTaskRow
from development.outcomes import (
    Answer,
    DevPlanChange,
    Flag,
    Move,
    ProjectPlanOutcome,
    ValidateOutcome,
)
from development.steps import StepInput


def task(task_id, title, position, state="ready", *, closing=False):
    return TaskRow(
        id=task_id,
        project_id=1,
        title=title,
        position=position,
        state=state,
        task_type="build",
        closing=closing,
    )


TASKS = [
    task(1, "A", 1, state="done"),
    task(2, "B", 2),
    task(3, "C", 3),
    task(5, "Old", 4, state="abandoned"),
    task(6, "D", 5),
    task(4, "Clean up", 6, closing=True),
]
PROJECT = ProjectRow(id=1, title="Widgets", goal="All the widgets")


def ids(note):
    return [r.id for r in note.responses]


def test_render_plan_change_marks_resulting_order():
    change = PlanChange.model_validate(
        {
            "project": {"title": "T2", "goal": "G2"},
            "ops": [
                {
                    "op": "create",
                    "task_type": "build",
                    "title": "N",
                    "description": "n",
                    "after": 1,
                },
                {
                    "op": "create",
                    "task_type": "build",
                    "title": "M",
                    "description": "m",
                    "after": "new:0",
                },
                {
                    "op": "create",
                    "task_type": "build",
                    "title": "Z",
                    "description": "z",
                    "after": None,
                },
                {"op": "edit", "task_id": 2, "title": "B2", "description": None},
                {"op": "move", "task_id": 3, "after": None},
                {"op": "abandon", "task_id": 6, "reason": "obsolete"},
            ],
        }
    )

    assert render_plan_change(TASKS, change) == (
        "**Title:** T2\n\n**Goal:** G2\n\n"
        "- ↕ C\n- A\n- + N\n- + M\n- ~ B2\n- ~~D~~ — obsolete\n- + Z\n- Clean up"
    )


def test_render_plan_change_edit_without_title_and_move_after():
    change = PlanChange.model_validate(
        {
            "ops": [
                {"op": "edit", "task_id": 2, "title": None, "description": "b"},
                {"op": "move", "task_id": 2, "after": 6},
            ]
        }
    )

    assert render_plan_change(TASKS, change) == ("- A\n- C\n- D\n- ~↕ B\n- Clean up")


def test_project_plan_note_breakdown_and_change():
    def request(*, breakdown):
        return ProjectPlanChangeRequested(
            project_id=1,
            step_id=7,
            change=PlanChange.model_validate(
                {
                    "ops": [
                        {
                            "op": "create",
                            "task_type": "build",
                            "title": "N",
                            "description": "n",
                            "after": None,
                        }
                    ]
                }
            ),
            summary="Adds N",
            breakdown=breakdown,
        )

    first = notes.project_plan_note(PROJECT, TASKS, 9, request(breakdown=True))
    later = notes.project_plan_note(PROJECT, TASKS, 9, request(breakdown=False))

    assert (first.kind, first.request_id, first.project_id) == ("review", 9, 1)
    assert ids(first) == ["approve", "request_changes", "abandon_project"]
    assert ids(later) == ["approve", "request_changes", "decline"]
    assert first.title == "Proposed plan"
    assert "Adds N" in first.body_md
    assert "- + N" in first.body_md
    assert first.provenance == {"project_id": "1", "step_id": "7", "request_id": "9"}


def test_task_plan_and_pr_notes():
    one = TASKS[1]
    plan = notes.review_note(
        "plan",
        PROJECT,
        one,
        11,
        StepAcceptRequested(step_id=8, summary="S"),
        "## B\n\nThe plan.",
    )
    pr = notes.pr_note(
        one,
        DevTaskRow(task_id=2, pr_url="https://github.com/o/r/pull/2"),
        12,
        PrMergeRequested(
            repo="o/r",
            pr_number=2,
            touches_platform=True,
            touches_core=True,
            summary="Looks good",
            findings=[finding("Missing test").as_line()],
        ),
        "**Validate (light)**\n\nPASS after 1 round(s)",
        "The description.",
        2,
        passed=True,
    )

    assert (plan.kind, plan.title, plan.task_id) == ("review", "Task plan: B", 2)
    assert ids(plan) == ["approve", "request_changes", "abandon_task"]
    assert "commit" not in plan.provenance
    assert "The plan." in plan.body_md
    assert "Links" not in plan.body_md
    assert plan.step_id == 8
    assert (pr.kind, pr.title) == ("review", "PR #2 is ready to merge")
    assert ids(pr) == ["approve", "request_changes", "abandon_task"]
    assert pr.responses[0].label == "Approve & merge PR #2"
    assert "PASS after 1 round(s)" in pr.body_md
    assert "Design: accepted Task design v2 · #/tasks/2" in pr.body_md
    assert "https://github.com/o/r/pull/2/files" in pr.body_md
    assert "changes Core itself" in pr.body_md
    assert "platform/" not in pr.body_md
    assert pr.provenance["pr"] == "2"


def test_restart_note_says_when_no_session_runs():
    restart = notes.restart_note(TASKS[1], [])
    assert "No Sessions are running." in restart.body_md


def test_steer_failure_restart_info_notes():
    steer = notes.steer_note(PROJECT, TASKS[1], step("execute", 2), "Did A.", "Which?")
    task_failure = notes.failure_note(PROJECT, TASKS[1], step("execute", 2), "boom")
    project_failure = notes.failure_note(PROJECT, None, step("plan", None), "boom")
    restart = notes.restart_note(TASKS[1], ["execute Step 9 (Task 'C')"])
    info = notes.info_note("Merged: B", "Done.", project_id=1, task_id=2)

    assert (steer.kind, ids(steer), steer.provenance["step_id"]) == (
        "question",
        ["answer"],
        "7",
    )
    assert steer.responses[0].takes_text
    assert "**Done so far**\n\nDid A." in steer.body_md
    assert steer.body_md.endswith("Which?")
    assert task_failure.kind == "decide"
    assert ids(task_failure) == ["retry", "abandon_task", "guidance"]
    assert ids(project_failure) == ["retry", "abandon_project", "guidance"]
    assert project_failure.task_id is None
    assert (restart.kind, ids(restart), restart.task_id) == (
        "decide",
        ["restart_now", "restart_when_idle", "later"],
        2,
    )
    assert [r.label for r in restart.responses] == [
        "Restart now",
        "Restart when idle",
        "Later",
    ]
    assert restart.responses[0].request == NoteRequest(
        type="CoreRestartRequested", payload={"mode": "now", "source_trust": None}
    )
    assert restart.responses[1].request == NoteRequest(
        type="CoreRestartRequested", payload={"mode": "when_idle", "source_trust": None}
    )
    assert restart.responses[2].request is None
    assert "- execute Step 9 (Task 'C')" in restart.body_md
    assert (info.kind, ids(info), info.title) == ("info", ["acknowledge"], "Merged: B")


STEER = Flag(
    what="The owner asked to cap the ledger at 3 rounds.",
    why="Rounds beyond 2 cannot happen: validate_max_rounds is 2.",
    suggestion="Keep the cap, or raise validate_max_rounds.",
    steer=True,
)
BEYOND = Flag(
    what="context.py:150 is a near-duplicate of _render_items.",
    why="Two renderers drift apart.",
    suggestion="A Task to merge them.",
)


def step(kind, task_id):
    return StepRow(id=7, app="development", project_id=1, task_id=task_id, kind=kind)


def test_a_flag_note_is_titled_by_the_flags_first_sentence():
    flag = Flag(
        what="Repo links lack a ref. Open question 1 asks which.",
        why="w",
        suggestion="s",
    )

    beyond = notes.beyond_flag_note(step("plan", None), flag)
    steer = notes.steer_flag_note(step("validate", 2), flag)

    assert beyond.title == "Repo links lack a ref."
    assert steer.title == "Repo links lack a ref."


def test_a_long_flag_title_is_cut_at_a_word():
    flag = Flag(what="a" * 70 + " " + "b" * 15 + " ccc", why="w", suggestion="s")

    title = notes.beyond_flag_note(step("plan", None), flag).title

    assert title == "a" * 70 + "…"


def test_a_flag_note_says_which_step_raised_it():
    on_project = notes.beyond_flag_note(step("plan", None), BEYOND)
    on_task = notes.steer_flag_note(step("validate", 2), STEER)

    assert on_project.body_md.startswith("Raised by the Project's plan Step.\n\n")
    assert on_task.body_md.startswith("Raised by the Task's validate Step.\n\n")
    assert (on_project.project_id, on_project.task_id) == (1, None)
    assert (on_task.project_id, on_task.task_id) == (1, 2)
    assert on_task.provenance == {
        "project_id": "1",
        "task_id": "2",
        "step_id": "7",
        "steer": "flag",
    }


def test_a_steer_flag_raises_a_note_without_stopping_the_task(dev):
    task_id, number = dev.task_validating()
    step_id = dev.latest_step(task_id).id

    dev.finish_step(
        step_id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Passed, with a doubt",
            verdict="pass",
            flags=[STEER, BEYOND],
            report=report(),
        ),
    )
    dev.drive()

    # A Steer Note for the steer flag, an Info Note for the one beyond scope.
    steers = [
        n for n in dev.notes(kind="question", task_id=task_id) if n.state == "open"
    ]
    assert len(steers) == 1
    assert steers[0].title == "The owner asked to cap the ledger at 3 rounds."
    assert STEER.what in steers[0].body_md
    assert STEER.why in steers[0].body_md
    assert STEER.suggestion in steers[0].body_md
    assert [r["id"] for r in steers[0].responses] == ["guidance", "acknowledge"]
    assert steers[0].provenance["steer"] == "flag"
    infos = [n for n in dev.notes(kind="info", task_id=task_id) if n.state == "open"]
    beyond = [n for n in infos if n.provenance.get("flag") == "beyond"]
    assert len(beyond) == 1
    for part in (BEYOND.what, BEYOND.why, BEYOND.suggestion):
        assert part in beyond[0].body_md
    assert [r["id"] for r in beyond[0].responses] == ["accept", "respond", "dismiss"]
    assert beyond[0].provenance["flag"] == "beyond"
    # The Task carried on: the Note holds no Request, nothing waits on the
    # answer, and the Task reached its merge gate, where it waits on the owner
    # for the merge and not for the steer.
    assert steers[0].request_id is None
    assert dev.task(task_id).blocked_reason != "awaiting an answer"
    assert [s.kind for s in dev.steps(task_id=task_id)] == [
        "design",
        "plan",
        "execute",
        "validate",
    ]
    _, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "held"
    assert dev.github.pr(REPO, number)["draft"] is False


def test_an_answered_steer_reaches_the_tasks_next_step(dev):
    task_id, number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Failed, with a doubt",
            verdict="fail",
            findings=[finding("No test")],
            flags=[STEER],
            report=report(),
        ),
    )
    dev.drive()
    steer = dev.open_note(kind="question", task_id=task_id)

    dev.answer(steer.id, "guidance", "Keep the cap; max rounds may rise.")
    dev.drive()

    # The Step the Note was raised about is done; its answer goes forward.
    execute = dev.latest_step(task_id)
    assert execute.kind == "execute"
    answers = [Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0")]
    dev.finish_step(execute.id, execute_done(number, answers=answers))
    dev.drive()
    assert dev.latest_step(task_id).kind == "validate"
    # Owner direction carries the answer to the Task's next execute Step.
    with dev.tx() as db:
        direction = owner_direction(db, db.get_one(TaskRow, task_id))
    assert direction.owner_steer == ["Keep the cap; max rounds may rise."]


def _flag_on_validate(dev, task_id):
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Passed, with a finding beyond scope",
            verdict="pass",
            flags=[BEYOND],
            report=report(),
        ),
    )
    dev.drive()
    return next(
        n for n in dev.notes(kind="info") if n.provenance.get("flag") == "beyond"
    )


def test_a_response_to_a_flag_asks_the_manager_and_its_plan_move_starts_a_plan(dev):
    task_id, _number = dev.task_validating()
    project_id = dev.task(task_id).project_id
    flag = _flag_on_validate(dev, task_id)

    dev.answer(flag.id, "respond", "Yes: add a Task to merge them.")
    dev.drive()

    asked = dev.latest_project_step(project_id)
    assert (asked.kind, asked.state) == ("manage", "pending")
    assert (
        StepInput.from_json(asked.input).owner_text == "Yes: add a Task to merge them."
    )
    assert dev.note(flag.id).state == "answered"
    dev.manage_approved(project_id, "plan", "Add the Task.", guidance="Merge them")

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state, step.task_id) == ("plan", "pending", None)
    inp = StepInput.from_json(step.input)
    assert inp.owner_asked
    # The owner's words stay apart from the Manager's guidance.
    assert inp.owner_text == "Yes: add a Task to merge them."
    assert inp.guidance == "Merge them"


def test_a_flag_note_says_what_each_response_does():
    beyond = notes.beyond_flag_note(step("plan", None), BEYOND)

    assert [r.label for r in beyond.responses] == [
        "Accept suggestion",
        "Reply",
        "Dismiss",
    ]
    assert beyond.responses[1].takes_text
    assert beyond.body_md.endswith(
        "**Accept suggestion** asks a Project plan Step to act on the suggestion. "
        "**Reply** sends it your own answer instead. "
        "**Dismiss** closes the flag and changes nothing."
    )


def test_accepting_a_flag_asks_the_manager_to_act_on_it(dev):
    task_id, _number = dev.task_validating()
    project_id = dev.task(task_id).project_id
    flag = _flag_on_validate(dev, task_id)

    dev.answer(flag.id, "accept")
    dev.drive()

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state, step.task_id) == ("manage", "pending", None)
    inp = StepInput.from_json(step.input)
    assert (inp.fork, inp.owner_text) == (
        "flag",
        "Accepted: act on the flag's suggestion.",
    )


def test_dismissing_a_flag_starts_no_step(dev):
    task_id, _number = dev.task_validating()
    project_id = dev.task(task_id).project_id
    flag = _flag_on_validate(dev, task_id)
    steps_before = len(dev.project_steps(project_id))

    dev.answer(flag.id, "dismiss")
    dev.drive()

    assert len(dev.project_steps(project_id)) == steps_before
    assert dev.note(flag.id).state == "answered"


def test_a_response_to_a_flag_of_a_finished_project_is_not_lost(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        ProjectPlanOutcome(
            status="done",
            summary="Nothing to plan",
            plan_change=DevPlanChange(),
            flags=[BEYOND],
        ),
    )
    dev.drive()
    dev.raise_note("Nothing left to do", project_id=project_id)
    dev.drive()
    # The open flag holds the Project; the owner ends it.
    dev.manager_completes(project_id)
    assert dev.project(project_id).state == "done"
    (flag,) = [
        n
        for n in dev.notes(state="open", kind="info", project_id=project_id)
        if n.provenance.get("flag") == "beyond"
    ]
    steps_before = len(dev.project_steps(project_id))

    dev.answer(flag.id, "respond", "Add a Task to merge them.")
    dev.drive()

    # No Step can start in a finished Project, so the owner is told.
    assert len(dev.project_steps(project_id)) == steps_before
    (told,) = [
        n
        for n in dev.notes(kind="info", project_id=project_id)
        if n.title.startswith("Response not acted on")
    ]
    assert "Add a Task to merge them." in told.body_md


def test_acknowledging_a_steer_carries_nothing_forward(dev):
    task_id, _number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Passed, with a doubt",
            verdict="pass",
            flags=[STEER],
            report=report(),
        ),
    )
    dev.drive()
    steer = dev.open_note(kind="question", task_id=task_id)

    dev.answer(steer.id, "acknowledge")
    dev.drive()

    with dev.tx() as db:
        direction = owner_direction(db, db.get_one(TaskRow, task_id))
    assert direction.owner_steer == []


def test_the_steer_window_closes_on_the_step_that_judged_it(dev):
    """A steer the owner answered before a passing validate stops carrying.

    The window is the one `owner_direction` already uses for feedback and
    comments: a pass closes it, because the owner's earlier words were judged
    by it.
    """
    task_id, number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Failed, with a doubt",
            verdict="fail",
            findings=[finding("No test")],
            flags=[STEER],
            report=report(),
        ),
    )
    dev.drive()
    steer = dev.open_note(kind="question", task_id=task_id)
    dev.answer(steer.id, "guidance", "Keep it.")
    dev.drive()
    answers = [Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0")]
    dev.finish_step(dev.latest_step(task_id).id, execute_done(number, answers=answers))
    dev.drive()
    raised_on = int(steer.provenance["step_id"])

    with dev.tx() as db:
        task = db.get_one(TaskRow, task_id)
        open_window = owner_steer(db, task, after_step_id=None)
        closed_by_that_step = owner_steer(db, task, after_step_id=raised_on)
        closed_by_an_earlier_step = owner_steer(db, task, after_step_id=raised_on - 1)

    assert open_window == ["Keep it."]
    # A Note raised on the Step that closed the window was judged by it.
    assert closed_by_that_step == []
    assert closed_by_an_earlier_step == ["Keep it."]


def _pr_note(
    description,
    design_version=2,
    review="REVIEW",
    *,
    touches_platform=False,
    touches_manifest=False,
):
    return notes.pr_note(
        TASKS[1],
        DevTaskRow(task_id=2, pr_url="https://github.com/o/r/pull/2"),
        12,
        PrMergeRequested(
            repo="o/r",
            pr_number=2,
            touches_platform=touches_platform,
            touches_manifest=touches_manifest,
            touches_core=False,
            summary="SUMMARY",
            findings=[],
        ),
        review,
        description,
        design_version,
        passed=True,
    ).body_md


def test_the_merge_note_sections_come_in_a_fixed_order():
    body = _pr_note("DESCRIPTION")
    marks = ["**Summary**", "**Description**", "REVIEW", "Design:", "Diff:"]
    positions = [body.index(mark) for mark in marks]
    assert positions == sorted(positions)


@pytest.mark.parametrize(
    ("touches_platform", "touches_manifest", "sentence"),
    [
        (
            True,
            False,
            (
                "This PR changes Core itself, so it waits for you even if you have "
                "trusted merges."
            ),
        ),
        (
            False,
            True,
            (
                "This PR changes an app's manifest, where its Policy, capabilities "
                "and Manager are declared, so it waits for you even if you have "
                "trusted merges."
            ),
        ),
        (
            True,
            True,
            (
                "This PR changes Core itself and an app's manifest, so it waits for "
                "you even if you have trusted merges."
            ),
        ),
    ],
)
def test_the_merge_note_says_why_it_is_pinned(
    touches_platform, touches_manifest, sentence
):
    body = _pr_note(
        "D", touches_platform=touches_platform, touches_manifest=touches_manifest
    )

    assert body.endswith(f"/files\n\n{sentence}")


def test_an_unpinned_merge_note_gives_no_reason_to_wait():
    assert "waits for you even if" not in _pr_note("D")


def test_the_merge_note_description_keeps_only_visual_record_images():
    good = "https://github.com/o/r/blob/abc/slug/after/a.png?raw=true"
    body = _pr_note(f"![ok]({good}) ![bad](https://evil.example/x.png)")
    assert f"![ok]({good})" in body
    assert "bad (https://evil.example/x.png)" in body
    assert "![bad]" not in body


def test_a_missing_description_is_unknown_and_an_empty_one_is_none():
    assert "**Description**\n\nUnknown: GitHub would not say." in _pr_note(None)
    assert "**Description**\n\nNone." in _pr_note("")
    assert "**Description**\n\nNone." in _pr_note("  \n")


def test_a_task_with_no_accepted_design_says_so():
    assert "- Design: No accepted design\n" in _pr_note("D", design_version=None)


def test_one_builder_makes_the_design_and_plan_review_notes():
    request = StepAcceptRequested(step_id=8, summary="S")
    design = notes.review_note("design", PROJECT, None, 11, request, "Body")
    plan = notes.review_note("plan", PROJECT, TASKS[1], 12, request, "Body")

    for note in (design, plan):
        assert note.kind == "review"
        assert note.why
        assert note.step_id == 8
        assert note.body_md == "S\n\nBody"
        assert all(r.starts for r in note.responses)
    assert [n.responses[0].starts for n in (design, plan)] == [
        "the plan Step",
        "the execute Step",
    ]
    assert ids(design)[2] == "abandon_project"
    assert ids(plan)[2] == "abandon_task"
    assert (plan.project_id, plan.task_id) == (1, 2)


def test_no_review_text_names_a_task_by_number_alone():
    request = StepAcceptRequested(step_id=8, summary="S")
    for artifact, task in (("design", None), ("plan", TASKS[1])):
        note = notes.review_note(artifact, PROJECT, task, 1, request, "Body")
        texts = [note.title, note.why]
        texts += [r.label for r in note.responses]
        texts += [r.starts for r in note.responses]
        for text in texts:
            reject_bare_task_number(text or "", artifact)


# What the owner reads names no Step, Fact, position, brief or internal rule.
LEAK = re.compile(
    (
        r"Step \d|Fact \d|Task \d|position|brief|merge_platform_pr|platform/|apps/"
        r"|\bfork\b"
    ),
    re.IGNORECASE,
)


def _step(kind="execute", task_id=2):
    return StepRow(id=41, app="development", project_id=1, task_id=task_id, kind=kind)


def _move(action, **fields):
    return Move(action=action, reason="Because.", **fields)


def _plan_request(*, breakdown):
    return ProjectPlanChangeRequested(
        project_id=1,
        step_id=7,
        change=PlanChange.model_validate({"ops": []}),
        summary="Adds N",
        breakdown=breakdown,
    )


def _pr():
    return notes.pr_note(
        TASKS[1],
        DevTaskRow(task_id=2, pr_url="https://github.com/o/r/pull/2"),
        12,
        PrMergeRequested(
            repo="o/r",
            pr_number=2,
            touches_platform=True,
            touches_core=True,
            summary="Looks good",
            findings=[],
        ),
        "review",
        "The description.",
        2,
        passed=True,
    )


def _fork_note(fork, action="execute", **fields):
    extra: dict[str, str | int] = {"beneath_id": 5} if fork == "beneath" else {}
    return notes.recommendation_note(
        PROJECT,
        TASKS[1],
        41,
        fork,
        _move(action, **fields),
        FORK_RESPONSES.get(fork, []),
        extra,
    )


NOTE_CASES = {
    "plan": lambda: notes.project_plan_note(
        PROJECT, TASKS, 9, _plan_request(breakdown=True)
    ),
    "plan change": lambda: notes.project_plan_note(
        PROJECT, TASKS, 9, _plan_request(breakdown=False)
    ),
    "pr": _pr,
    "question": lambda: notes.steer_note(PROJECT, TASKS[1], _step(), "Did A.", "Why?"),
    "steer flag": lambda: notes.steer_flag_note(_step("validate"), STEER),
    "beyond flag": lambda: notes.beyond_flag_note(_step("plan", None), BEYOND),
    "task failure": lambda: notes.failure_note(PROJECT, TASKS[1], _step(), "boom"),
    "project failure": lambda: notes.failure_note(
        PROJECT, None, _step("plan", None), "boom"
    ),
    "unknown step kind": lambda: notes.failure_note(
        PROJECT, TASKS[1], _step("polish"), "boom"
    ),
    "empty plan": lambda: notes.empty_breakdown_note(PROJECT, 41, "Nothing."),
    "github": lambda: notes.github_failure_note(TASKS[1], 41, "503"),
    "checks": lambda: notes.checks_failing_note(
        TASKS[1],
        41,
        [
            RemoteCheck(
                run_id=1,
                name="lint",
                app="ci",
                state="fail",
                url="https://x",
                output="",
            )
        ],
    ),
    "restack": lambda: notes.stack_failure_note(TASKS[1], "refused", "restack"),
    "retarget": lambda: notes.stack_failure_note(TASKS[1], "refused", "retarget"),
    **{
        f"recommend {fork}": (lambda fork=fork: _fork_note(fork))
        for fork in ("stop", "rounds", "comments", "beneath", "flag", "owner_note")
    },
    "recommend idle": lambda: _fork_note("idle", "plan"),
    "recommend none": lambda: _fork_note("rounds", "none"),
    "recommend replan": lambda: _fork_note("beneath", "replan"),
    "recommend with alternative": lambda: _fork_note(
        "stop", "execute", alternatives=["Wait."]
    ),
    "could not judge": lambda: notes.unavailable_note(
        PROJECT, TASKS[1], "rounds", "cause", "{}"
    ),
    "restart": lambda: notes.restart_note(
        TASKS[1], ["the design Step of B (#2)", "the plan Step of Widgets"]
    ),
    "review unplanned": lambda: notes.review_unplanned_note(
        PROJECT, 41, "s", declined=True
    ),
}


@pytest.mark.parametrize("build", NOTE_CASES.values(), ids=NOTE_CASES)
def test_no_note_text_leaks_an_internal_name(build):
    note = build()

    check_template(note)
    assert (note.why or "").strip()
    fields = {"title": note.title, "why": note.why, "exact_action": note.exact_action}
    for response in note.responses:
        fields[f"label of {response.id}"] = response.label
        fields[f"starts of {response.id}"] = response.starts
    for name, text in fields.items():
        assert not LEAK.search(text or ""), f"{name}: {text!r}"
    if note.kind in {"decide", "review"}:
        assert all(r.starts for r in note.responses)


def test_the_failure_notes_say_what_failed_and_what_each_button_starts():
    failed = NOTE_CASES["task failure"]()
    unknown = NOTE_CASES["unknown step kind"]()
    project = NOTE_CASES["project failure"]()

    assert failed.title == "The execute Step failed twice"
    assert (failed.why or "").startswith("It failed on the same work two times")
    assert [(r.id, r.starts) for r in failed.responses] == [
        ("retry", "the execute Step runs again"),
        ("abandon_task", "the Task is dropped"),
        ("guidance", "the execute Step runs again with your text"),
    ]
    assert failed.body_md.endswith("boom")
    assert unknown.title == "The polish Step failed twice"
    assert project.title == "The plan Step failed twice"
    assert ids(project) == ["retry", "abandon_project", "guidance"]


def test_the_other_failure_notes_use_the_tables_wording():
    empty = NOTE_CASES["empty plan"]()
    github = NOTE_CASES["github"]()
    checks = NOTE_CASES["checks"]()
    restack = NOTE_CASES["restack"]()
    retarget = NOTE_CASES["retarget"]()

    assert (empty.title, ids(empty)) == (
        "The plan has no Tasks",
        ["retry", "abandon_project"],
    )
    assert empty.responses[0].starts == "the plan Step runs again"
    assert github.title == "Could not ask for the merge"
    assert github.responses[0].starts == "the merge request is made again"
    assert checks.title == "Checks on the PR are failing"
    assert ids(checks) == ["guidance", "abandon_task"]
    assert checks.responses[0].starts == "the execute Step runs again with your text"
    assert restack.title == "Could not rebase the Task"
    assert restack.responses[0].starts == "the rebase runs again"
    assert retarget.title == "Could not move the PR to the base branch"
    assert retarget.responses[0].starts == "the PR is moved again"
    assert "B (#2)" in restack.body_md


def test_the_question_flag_and_pr_notes_say_what_each_button_starts():
    question = NOTE_CASES["question"]()
    steer = NOTE_CASES["steer flag"]()
    beyond = NOTE_CASES["beyond flag"]()
    pr = NOTE_CASES["pr"]()

    assert question.title == "A question about the execute Step"
    assert (
        question.responses[0].starts == "the execute Step carries on with your answer"
    )
    assert [r.starts for r in steer.responses] == [
        "your words reach the next Step of this Task",
        "nothing; the Task carries on",
    ]
    assert beyond.kind == "info"
    assert not any(r.starts for r in beyond.responses)
    assert ids(beyond) == ["accept", "respond", "dismiss"]
    assert [r.starts for r in pr.responses] == [
        "merging PR #2",
        "the execute Step runs again with your text",
        "the Task is dropped and its PR closed",
    ]
    assert ids(pr) == ["approve", "request_changes", "abandon_task"]


def test_a_recommendation_says_why_and_what_do_it_starts():
    execute = NOTE_CASES["recommend rounds"]()
    none = NOTE_CASES["recommend none"]()
    idle = NOTE_CASES["recommend idle"]()

    assert execute.title == "Execute again"
    assert execute.why == notes.FORK_WHY["rounds"]
    assert execute.responses[0].starts == "the execute Step runs again"
    assert none.title == "Nothing to do"
    assert "do_it" not in ids(none)
    assert idle.why == "Nothing is running; the Manager has a next move."


def test_restart_and_could_not_judge_notes_name_no_internals():
    restart = NOTE_CASES["restart"]()
    judge = NOTE_CASES["could not judge"]()

    assert restart.title == "Core changed: restart?"
    assert "B (#2)" in restart.body_md
    assert "- the design Step of B (#2)" in restart.body_md
    assert judge.title == "The Manager could not decide"
    assert ids(judge) == ["run_again", "abandon_task"]
    assert "Fact" not in judge.body_md


def test_a_note_raised_with_the_old_response_ids_keeps_them():
    # Behaviour behind the buttons: ids and requests are what answers match on.
    assert notes.retry("x").id == notes.RETRY.id
    assert notes.guidance("x").takes_text
    restart = NOTE_CASES["restart"]()
    assert [r.id for r in restart.responses] == [
        "restart_now",
        "restart_when_idle",
        "later",
    ]


def test_a_flag_recommendation_does_not_claim_the_owner_raised_it():
    flag, owner = NOTE_CASES["recommend flag"](), NOTE_CASES["recommend owner_note"]()

    assert flag.why == "The Manager has a recommendation about a flag."
    assert owner.why == "The Manager has a recommendation for what you raised."


def test_a_project_steer_flag_promises_the_next_design_or_plan_step():
    note = notes.steer_flag_note(_step("design", None), STEER)

    assert note.why == (
        "The design Step found something to steer. The Project carries on either way."
    )
    assert note.body_md.endswith(
        "The Project carries on either way; your reply starts nothing itself, "
        "and reaches the Project's next design or plan Step."
    )
    assert [r.starts for r in note.responses] == [
        "nothing; your words reach this Project's next design or plan Step",
        "nothing; the Project carries on",
    ]


@pytest.mark.parametrize(
    ("paused", "reason"),
    [
        (False, "The Manager is judging it"),
        (True, "The Manager will judge it once the Project is unpaused"),
    ],
)
def test_a_note_on_a_project_is_cleared_saying_when_it_is_judged(dev, paused, reason):
    project_id = dev.project_with_tasks("One")
    if paused:
        dev.owner(ProjectPauseRequested(project_id=project_id))
    note_id = dev.raise_note("Change it", project_id=project_id)
    dev.drive()

    (cleared,) = [p for p in dev.payloads("NoteCleared") if p.note_id == note_id]
    assert cleared.reason == reason
