"""The full Project flow of design § Testing, end to end, through the HTTP API."""

from sqlalchemy import select

from core.history import FactRow
from e2e.harness import (
    REPO,
    breakdown,
    execute,
    file_on_main,
    manage,
    no_change,
    note,
    project,
    project_design,
    project_steps,
    review,
    revision,
    task,
    task_plan,
    task_steps,
    validate,
)

CLEANUP = "Project review: refactor and pitfalls"

SCENARIO = {
    "project-design": [project_design("# Demo\n\n## Design\n\nTwo small files.\n")],
    "project-plan": [
        breakdown("Task one", "Task two"),
        no_change(),  # after Task one merges
        no_change(),  # after Task two merges
        revision("Demo, revised", "Demo, with a revised goal."),  # the owner's Note
    ],
    "design": [
        task_plan("## Task one\n\n### Design\n\nAdd src/one.py.\n"),
        task_plan("## Task two\n\n### Design\n\nAdd src/two.py.\n"),
    ],
    "plan": [
        task_plan("## Task one\n\n### Plan\n\nAdd src/one.py.\n"),
        task_plan(
            "## Task one\n\nAdd src/one.py.\n\n## Task two\n\n### Plan\n\n"
            "Add src/two.py.\n",
        ),
    ],
    "execute": [
        execute("src/one.py", "ONE = 1\n", open_pr=True),
        execute("src/one.py", "ONE = 1  # covered by test_one\n"),
        execute("src/two.py", "TWO = 2\n", open_pr=True),
        execute("src/two.py", "SECOND = 2\n"),
        execute("NOTES.md", "The design now lives in the code.\n", open_pr=True),
    ],
    "review": [review(["src/two.py repeats src/one.py"])],
    "validate": [
        validate("fail", ["src/one.py has no test"]),
        # A pass raises no finding: an observation beyond must-fix is deferred.
        validate("pass", deferred=["ONE could be named more clearly"]),
        validate("pass"),
        validate("pass"),
        validate("pass"),
    ],
    "project-validate": [validate("pass")],
    "project-manage": [
        manage("execute", "It is a real change.", item_ids="$ITEMS"),  # a comment
        manage("plan", "The owner wants the project renamed."),  # the owner's Note
    ],
}


def origin_fact_types(db):
    """The types of the Note Facts before the Project was created, with its creation."""
    types = db.scalars(
        select(FactRow.type)
        .where(FactRow.type.in_(["NoteRaised", "NoteForwarded", "ProjectCreated"]))
        .order_by(FactRow.id)
    )
    before_project = []
    for fact_type in types:
        before_project.append(fact_type)
        if fact_type == "ProjectCreated":
            break
    return before_project


def done_project_steps(db):
    return [step for step in project_steps(db) if step.state == "done"]


async def approve_project_design(cut):
    """Approve the Project design at its gate."""
    note = await cut.open_note(
        kind="review", title_contains="Project design: Project: demo"
    )
    assert "Two small files." in note.body_md
    await cut.answer(note.id, "approve")


async def raise_and_approve_breakdown(cut):
    """Raise the Project's Note, approve its design, then its breakdown."""
    raised = await cut.api.post(
        "/api/notes", json={"text": "Project: demo", "subject": {"repo": REPO}}
    )
    raised.raise_for_status()
    await approve_project_design(cut)
    breakdown_note = await cut.open_note(kind="review", title_contains="Plan for")
    assert "Task one" in breakdown_note.body_md
    assert "Task two" in breakdown_note.body_md
    # The Note went through the noticeboard: forwarded before the Project.
    assert await cut.read(origin_fact_types) == [
        "NoteRaised",
        "NoteForwarded",
        "ProjectCreated",
    ]
    await cut.answer(breakdown_note.id, "approve")


async def approve_design_and_plan(cut, title):
    """Approve a Task's design at its gate, then its plan at the next."""
    for what in ("design", "plan"):
        note = await cut.open_note(title_contains=f"Task {what}: {title}")
        await cut.answer(note.id, "approve")


async def approve_manager(cut, what):
    """Approve the Manager's recommendation to `what`."""
    note = await cut.open_note(
        kind="decide", title_contains=f"Manager recommends: {what}"
    )
    await cut.answer(note.id, "do_it")


async def assert_plans_stored(cut):
    """Check each Task's plan was stored and accepted with its gate; return the id."""
    project_id = await cut.read(lambda db: project(db).id)
    listed = (await cut.api.get(f"/api/projects/{project_id}/documents")).json()
    assert [(d["kind"], d["version"], d["state"]) for d in listed] == [
        ("project_design", 1, "accepted"),
        ("task_plan", 1, "superseded"),  # Task one's design
        ("task_plan", 2, "accepted"),  # its plan
        ("task_plan", 1, "superseded"),
        ("task_plan", 2, "accepted"),
    ]
    first = await cut.api.get(f"/api/projects/{project_id}/documents/{listed[1]['id']}")
    assert first.text.startswith("## Task one")
    return project_id


async def test_full_project(start_core):
    async with start_core(SCENARIO) as cut:
        # 1. Raise a Note, approve the Project design, then the breakdown.
        await raise_and_approve_breakdown(cut)

        # 2. Task one: plan, approve, execute, validate fail, execute, validate
        # pass, approve the merge.
        await approve_design_and_plan(cut, "Task one")
        pr_note = await cut.open_note(title_contains="ready: Task one")
        # The whole review, with the nit deferred rather than raised.
        assert "PASS after 2 round(s)" in pr_note.body_md
        assert "**Findings**\n\n- r1 tests · src/one.py:1 — src/one.py has no test" in (
            pr_note.body_md
        )
        assert "→ fixed: see the commit" in pr_note.body_md
        assert "ONE could be named more clearly (for the Project review)" in (
            pr_note.body_md
        )
        assert "**Steer**\n\nNone." in pr_note.body_md
        assert [s.kind for s in await cut.read(task_steps, "Task one")] == [
            "design",
            "plan",
            "execute",
            "validate",
            "execute",
            "validate",
        ]
        await cut.answer(pr_note.id, "approve")
        await cut.wait_for(lambda db: task(db, "Task one").state == "done")
        one_pr = await cut.pr_number("Task one")
        assert cut.github.pr(REPO, one_pr)["state"] == "merged"
        assert (
            file_on_main(cut.github, "src/one.py") == "ONE = 1  # covered by test_one\n"
        )

        # 3. A Project plan Step with no change: no Note, Task two starts.
        await cut.wait_for(lambda db: len(done_project_steps(db)) == 3)
        await approve_design_and_plan(cut, "Task two")

        # 4. Task two: a comment while it waits at merge_pr clears the Note;
        # execute and validate run again, then a new Review Note, then merge.
        held = await cut.open_note(title_contains="ready: Task two")
        two_pr = await cut.pr_number("Task two")
        cut.github.add_comment(REPO, two_pr, "robbie-sp", "please rename TWO")
        await cut.sweep()
        await cut.wait_for(lambda db: note(db, held.id).state == "cleared")
        await approve_manager(cut, "execute again")
        again = await cut.open_note(title_contains="ready: Task two")
        assert again.id != held.id
        comment_execute = (await cut.read(task_steps, "Task two"))[-2]
        assert comment_execute.kind == "execute"
        assert [c["body"] for c in comment_execute.input["comments"]] == [
            "please rename TWO"
        ]
        await cut.answer(again.id, "approve")
        await cut.wait_for(lambda db: task(db, "Task two").state == "done")
        assert file_on_main(cut.github, "src/two.py") == "SECOND = 2\n"

        # 5. A Note about the Project, a plan change, approved.
        await cut.wait_for(lambda db: len(done_project_steps(db)) == 4)
        project_id = await assert_plans_stored(cut)
        about = await cut.api.post(
            "/api/notes", json={"text": "Rename the project", "project_id": project_id}
        )
        about.raise_for_status()
        await approve_manager(cut, "revisit the plan")
        change_note = await cut.open_note(kind="review", title_contains="Plan for")
        assert "Demo, revised" in change_note.body_md
        await cut.answer(change_note.id, "approve")
        await cut.wait_for(lambda db: project(db).title == "Demo, revised")

        # 6. Cleanup, then Project validate, then the Project is complete.
        await cut.answer(
            (await cut.open_note(title_contains=f"ready: {CLEANUP}")).id, "approve"
        )
        validated = await cut.open_note(
            kind="review", title_contains="Project validate: Demo, revised"
        )
        assert "**Verdict:** pass" in validated.body_md
        assert await cut.read(lambda db: project(db).state) == "active"
        await cut.answer(validated.id, "approve")
        await cut.wait_for(lambda db: project(db).state == "done")
        await cut.open_note(kind="info", title_contains="Project complete")
        assert file_on_main(cut.github, "NOTES.md") is not None
        every_note = (await cut.api.get("/api/notes", params={"state": "all"})).json()
        assert not [n for n in every_note if n["title"].startswith("No plan change")]
