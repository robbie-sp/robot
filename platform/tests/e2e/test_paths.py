"""The failure and side paths of design § Testing, end to end."""

from sqlalchemy import select

from core.route import RequestRow
from core.work import SessionRow
from e2e.harness import (
    REPO,
    bad_json,
    breakdown,
    crash,
    execute,
    hang,
    manage,
    needs_input,
    no_change,
    note,
    project_design,
    project_steps,
    review,
    task,
    task_plan,
    task_steps,
    validate,
)


def one_task_scenario(**kinds):
    """A Project of one build Task; `kinds` replaces a kind's entries."""
    return {
        "project-design": [project_design("# Demo\n")],
        "project-plan": [breakdown("Task one"), no_change()],
        "project-review": [review()],
        "project-manage": [manage("none", "Nothing is left to review.")],
        "design": [task_plan("## Task one\n\nGoal.\n")],
        "plan": [task_plan("## Task one\n\nAdd src/one.py.\n")],
        "execute": [execute("src/one.py", "ONE = 1\n", open_pr=True)],
        "validate": [validate("pass")],
    } | kinds


async def start_project(cut):
    """Raise the Note for a new Project; approve its design, then its breakdown."""
    raised = await cut.api.post(
        "/api/notes", json={"text": "Project: demo", "subject": {"repo": REPO}}
    )
    raised.raise_for_status()
    design = await cut.open_note(title_contains="Project design:")
    await cut.answer(design.id, "approve")
    await cut.answer(
        (await cut.open_note(title_contains="Proposed plan")).id, "approve"
    )


async def reach_pr_note(cut):
    """Start the Project, approve Task one's plan, return its PR Review Note."""
    await start_project(cut)
    await cut.answer(
        (await cut.open_note(title_contains="Task design: Task one")).id, "approve"
    )
    await cut.answer(
        (await cut.open_note(title_contains="Task plan: Task one")).id, "approve"
    )
    return await cut.open_note(
        title_contains="is ready to merge", task_title="Task one"
    )


def sessions_of(db, step):
    return list(
        db.scalars(
            select(SessionRow)
            .where(SessionRow.step_id == step.id)
            .order_by(SessionRow.id)
        )
    )


async def test_failure_retry_then_decide(start_core):
    scenario = one_task_scenario(
        design=[crash(), bad_json(), task_plan("## Task one\n")]
    )
    async with start_core(scenario) as cut:
        await start_project(cut)
        decide = await cut.open_note(
            kind="decide", title_contains="failed twice", task_title="Task one"
        )
        assert "outcome is not valid JSON" in decide.body_md
        await cut.wait_for(lambda db: task(db, "Task one").state == "blocked")
        assert [s.state for s in await cut.read(task_steps, "Task one")] == [
            "failed",
            "failed",
        ]
        await cut.answer(decide.id, "retry")
        await cut.open_note(title_contains="Task design: Task one")
        await cut.wait_for(lambda db: task(db, "Task one").consecutive_failures == 0)


async def test_needs_input_steer_answer(start_core):
    scenario = one_task_scenario(
        design=[needs_input("Which database?"), task_plan("## Task one\n")],
        **{"project-manage": [manage("none", "No document names the database.")]},
    )
    async with start_core(scenario) as cut:
        await start_project(cut)
        steer = await cut.open_note(
            kind="question", title_contains="A question about", task_title="Task one"
        )
        assert steer.body_md.endswith("Which database?")
        assert "No document names the database." in steer.body_md
        await cut.wait_for(lambda db: task(db, "Task one").state == "blocked")
        await cut.answer(steer.id, "answer", "SQLite")
        await cut.open_note(title_contains="Task design: Task one")
        plans = await cut.read(task_steps, "Task one")
        assert [s.kind for s in plans] == ["design", "design"]
        assert plans[1].input["qa"] == [
            {"question": "Which database?", "answer": "SQLite"}
        ]


async def test_merge_failure_reruns_execute(start_core):
    scenario = one_task_scenario(
        execute=[
            execute("src/one.py", "ONE = 1\n", open_pr=True),
            execute("src/one.py", "ONE = 1  # rebased\n"),
        ],
        validate=[validate("pass"), validate("pass")],
    )
    async with start_core(scenario) as cut:
        pr_note = await reach_pr_note(cut)
        cut.github.refuse_next_merge("merge conflict in src/one.py")
        await cut.answer(pr_note.id, "approve")
        again = await cut.open_note(
            title_contains="is ready to merge", task_title="Task one"
        )
        steps = await cut.read(task_steps, "Task one")
        assert [s.kind for s in steps] == [
            "design",
            "plan",
            "execute",
            "validate",
            "execute",
            "validate",
        ]
        assert "merge conflict in src/one.py" in steps[4].input["merge_error"]
        await cut.answer(again.id, "approve")
        await cut.wait_for(lambda db: task(db, "Task one").state == "done")


def hanging_in_plan(runtime_dir):
    """Whether Task one's first plan Session runs and its pi took its entry."""

    def hanging(db):
        steps = task_steps(db, "Task one")
        if not steps:
            return False
        sessions = sessions_of(db, steps[0])
        if [s.state for s in sessions] != ["running"]:
            return False
        events = runtime_dir / "artifacts" / "sessions" / sessions[0].run_id
        log = events / "events.jsonl"
        return log.exists() and "agent_start" in log.read_text()

    return hanging


async def test_restart_recovery(start_core):
    scenario = one_task_scenario(design=[hang(), task_plan("## Task one\n")])
    async with start_core(scenario) as cut:
        await start_project(cut)
        await cut.wait_for(hanging_in_plan(cut.config.runtime_dir))
    async with start_core() as cut:
        await cut.open_note(title_contains="Task design: Task one")
        plans = await cut.read(task_steps, "Task one")
        assert [s.state for s in plans] == ["interrupted", "held"]
        assert [s.state for s in await cut.read(sessions_of, plans[0])] == [
            "interrupted"
        ]
        assert await cut.read(lambda db: task(db, "Task one").consecutive_failures) == 0


async def test_pr_closed_on_github(start_core):
    async with start_core(one_task_scenario()) as cut:
        pr_note = await reach_pr_note(cut)
        number = await cut.pr_number("Task one")
        cut.github.close_on_github(REPO, number)
        await cut.sweep()
        await cut.wait_for(lambda db: task(db, "Task one").state == "abandoned")
        await cut.wait_for(lambda db: note(db, pr_note.id).state == "cleared")
        await cut.open_note(kind="info", title_contains="Task abandoned: Task one")
        # Nothing is done to review, so the abandonment asks the Manager.
        await cut.wait_for(
            lambda db: (
                [s.kind for s in project_steps(db)] == ["design", "plan", "manage"]
            )
        )


async def test_platform_pr_uses_platform_gate(start_core):
    scenario = one_task_scenario(
        execute=[
            execute("platform/core/feature.py", "FEATURE = 1\n", open_pr=True),
        ]
    )
    async with start_core(scenario) as cut:
        pr_note = await reach_pr_note(cut)
        assert "changes Core itself" in pr_note.body_md
        request = await cut.read(lambda db: db.get_one(RequestRow, pr_note.request_id))
        assert (request.gate, request.state) == ("merge_platform_pr", "held")
        await cut.answer(pr_note.id, "approve")
        await cut.wait_for(lambda db: task(db, "Task one").state == "done")
        restart = await cut.open_note(kind="decide", title_contains="Core changed")
        await cut.answer(restart.id, "later")


async def test_task_with_no_project_is_refused(start_core):
    """Development requires every Task to belong to a Project."""
    async with start_core() as cut:
        created = await cut.api.post(
            "/api/tasks",
            json={
                "app": "development",
                "task_type": "build",
                "title": "Loose task",
                "description": "No Project.",
            },
        )
        assert created.status_code == 400
        assert (await cut.api.get("/api/tasks")).json() == []
