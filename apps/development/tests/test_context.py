import re
from pathlib import Path
from typing import get_args

import pytest
from manager_support import (
    FULL_CHECK,
    REPO,
    base_repo,
    finding,
    report,
    validate_done,
)
from sqlalchemy import select
from work_support import add_tasks, create_project, start_step

from core.db import transaction
from core.history import FactContext
from core.work import (
    PlanChange,
    ProjectPlanChangeRequested,
    ProjectReviseRequested,
    ProjectRow,
    StepRow,
    TaskRow,
)
from development.context import KIND_SHAPES, LEDGER_KINDS, _contract, render_context
from development.documents import Selection, WorkingDocument
from development.manager import notes
from development.models import DevDocumentRow, DevProjectRow, DevTaskRow
from development.outcomes import (
    Answer,
    Dropped,
    ExecuteOutcome,
    Lens,
    Recommendation,
    ValidateOutcome,
)
from development.steps import (
    CheckRef,
    CommentRef,
    DevelopmentSessions,
    FlagRef,
    SpikeAsk,
    SpikeResult,
    StepInput,
)

OUTCOME_PATH = Path("/tmp/outcome.json")  # noqa: S108
WORKDIR = Path("/tmp/worktree")  # noqa: S108


def section(text, heading):
    """The text under `## <heading>`, up to the next context heading."""
    return re.split(r"\n## (?!Task )", text.split(f"## {heading}\n", 1)[1])[0]


def setup(db, router, step_kind="execute", **step_input):
    project_id = create_project(db, router, slug="attended")
    _, second = add_tasks(db, router, project_id, "Intake", "Session console")
    step_id = start_step(db, router, project_id, second, kind=step_kind, **step_input)
    return project_id, second, step_id


def render(db, step_id, inp, selection=None):
    step = db.get_one(StepRow, step_id)
    project = db.get_one(ProjectRow, step.project_id)
    tasks = list(
        db.scalars(
            select(TaskRow)
            .where(TaskRow.project_id == project.id)
            .order_by(TaskRow.position)
        )
    )
    this_task = (
        None
        if step.task_id is None
        else (db.get_one(TaskRow, step.task_id), db.get_one(DevTaskRow, step.task_id))
    )
    return render_context(
        project,
        db.get_one(DevProjectRow, project.id),
        tasks,
        this_task,
        step,
        inp,
        selection or Selection([], []),
    )


def test_context_sections_in_order(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(feedback="x"))
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert [h.split(":")[0] for h in headings if not h.startswith("## Task ")] == [
        "## Project goal",
        "## Tasks",
        "## This Task",
        "## Step",
        "## Working documents",
        "## Input",
        "## Outcome contract",
    ]


def test_context_includes_only_nonempty_input(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(feedback="Please add tests"))
    inp = section(text, "Input")
    assert "Please add tests" in inp
    assert "merge_error" not in inp
    assert "findings" not in inp


def test_context_renders_every_input_field(engine, router):
    inp = StepInput(
        feedback="fb",
        comments=[
            CommentRef(
                item_id="c1",
                author="robbie-sp",
                body="rename this",
                url="https://example/c1",
                path="a.py",
                line=3,
            )
        ],
        checks=[
            CheckRef(
                item_id="k1",
                kind="check_failed",
                name="lint",
                url="https://example/run/1",
                output="2 errors",
            )
        ],
        findings=[finding("missing test")],
        owner_text="steer me",
        flag=FlagRef(title="Flag: split it", body="the body"),
        qa=[{"question": "which db?", "answer": "sqlite"}],
        merge_error="conflict",
        guidance="try again",
        owner_asked=True,
        breakdown=True,
        previous_failure="invalid outcome: op 0: task 9 is blocked, not ready",
    )
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, inp)
    rendered = section(text, "Input")
    for expected in (
        "fb",
        "rename this",
        "a.py:3",
        "[k1] lint (https://example/run/1): 2 errors",
        "missing test",
        "steer me",
        "flag (the flag the owner responded to)",
        "title: Flag: split it",
        "body:\n    the body",
        "which db?",
        "sqlite",
        "merge_error",
        "conflict",
        "try again",
        "owner_asked",
        "breakdown",
        "previous_failure",
        "invalid outcome: op 0: task 9 is blocked, not ready",
    ):
        assert expected in rendered


def test_a_multi_paragraph_flag_body_stays_indented_under_the_flag(engine, router):
    inp = StepInput(flag=FlagRef(title="T", body="first\n\nsecond"))
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, inp)
    assert "  body:\n    first\n\n    second" in section(text, "Input")


def test_each_multi_paragraph_owner_steer_stays_indented_under_its_bullet(
    engine, router
):
    inp = StepInput(owner_steer=["first\n\n  second", "third"])
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, inp)
    assert "  - first\n\n      second\n  - third" in section(text, "Input")


def test_input_shows_no_flag_when_there_is_none(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(owner_text="hi"))
    assert "flag" not in section(text, "Input")


def test_context_without_documents_says_so(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput())
    assert "- none yet" in section(text, "Working documents")


def test_context_names_each_document_and_what_is_unwritten(engine, router):
    row = DevDocumentRow(
        id=1, kind="project_design", version=2, state="accepted", body="B"
    )
    selection = Selection(
        [WorkingDocument("Project design (accepted, v2)", row, "project_design")],
        ["- Task 1 (Intake) has no plan document: read its section"],
    )
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(), selection)
    documents = section(text, "Working documents")
    assert "Project design (accepted, v2): `.working-documents/project_design/" in (
        documents
    )
    assert "Task 1 (Intake) has no plan document" in documents
    assert "$ROBOT_DOCUMENT_DIR" not in documents


def test_a_task_plan_step_is_told_where_to_write_its_document(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        _, second = add_tasks(db, router, project_id, "Intake", "Session console")
        step_id = start_step(db, router, project_id, second, kind="plan")
        text = render(db, step_id, StepInput())
    assert "$ROBOT_DOCUMENT_DIR/document.md" in section(text, "Working documents")
    assert "document.md" in section(text, "Outcome contract")
    assert "commit_sha" not in text


def test_a_project_design_step_is_told_where_to_write_its_document(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        step_id = start_step(db, router, project_id, kind="design")
        text = render(db, step_id, StepInput())
    assert "$ROBOT_DOCUMENT_DIR/document.md" in section(text, "Working documents")
    assert "document.md" in section(text, "Outcome contract")
    assert "plan_change" not in text


def test_a_project_plan_step_is_not_told_to_write_a_document(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        step_id = start_step(db, router, project_id)
        text = render(db, step_id, StepInput())
    assert "ROBOT_DOCUMENT_DIR" not in text
    assert "plan_change" in section(text, "Outcome contract")


def test_context_task_list_marks_this_task_and_base_branch(engine, router):
    with transaction(engine) as db:
        project_id, second, step_id = setup(db, router)
        first = db.scalars(
            select(TaskRow.id).where(
                TaskRow.project_id == project_id, TaskRow.position == 1
            )
        ).one()
        text = render(db, step_id, StepInput())
    tasks = section(text, "Tasks")
    assert f"1. Intake (ready, id {first})" in tasks
    assert f"2. Session console (active, id {second}) ← this Task" in tasks
    assert "Project review: refactor and pitfalls" in tasks
    this_task = section(text, "This Task")
    assert "base branch: main" in this_task
    assert "Session console" in this_task


def test_context_project_plan_step_lists_task_descriptions(engine, router):
    with transaction(engine) as db:
        project_id, second, _ = setup(db, router)
        db.get_one(TaskRow, second).description = "First.\n\nSecond: 3. not a Task"
        db.flush()
        first = db.scalars(
            select(TaskRow.id).where(
                TaskRow.project_id == project_id, TaskRow.position == 1
            )
        ).one()
        step_id = start_step(db, router, project_id, breakdown=True)
        text = render(db, step_id, StepInput(breakdown=True))
    tasks = section(text, "Tasks")
    assert f"1. Intake (ready, task_id {first})\n   Intake." in tasks
    assert "   First.\n\n   Second: 3. not a Task" in tasks


def test_context_project_plan_step_names_each_task_by_the_id_its_ops_take(
    engine, router
):
    with transaction(engine) as db:
        project_id, second, _ = setup(db, router)
        first = db.scalars(
            select(TaskRow.id).where(
                TaskRow.project_id == project_id, TaskRow.position == 1
            )
        ).one()
        step_id = start_step(db, router, project_id, breakdown=True)
        text = render(db, step_id, StepInput(breakdown=True))
    tasks = section(text, "Tasks")
    assert f"1. Intake (ready, task_id {first})" in tasks
    assert (
        f"2. Session console (active, task_id {second}, no plan op may touch it)"
        in tasks
    )


def test_context_project_plan_step_renders_blank_description_cleanly(engine, router):
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        rows = list(
            db.scalars(
                select(TaskRow)
                .where(TaskRow.project_id == project_id)
                .order_by(TaskRow.position)
            )
        )
        rows[0].description = ""
        rows[1].description = "  \n "
        for row in rows[2:]:
            row.description = ""
        db.flush()
        step_id = start_step(db, router, project_id, breakdown=True)
        text = render(db, step_id, StepInput(breakdown=True))
    lines = section(text, "Tasks").rstrip("\n").split("\n")
    assert len(lines) == len(rows)
    assert all(re.match(r"\d+\. ", line) for line in lines)


def test_context_other_steps_keep_one_line_per_task(engine, router):
    with transaction(engine) as db:
        project_id, second, step_id = setup(db, router)
        plan_id = start_step(db, router, project_id, second, kind="plan")
        validate_id = start_step(db, router, project_id, kind="review")
        count = len(
            db.scalars(select(TaskRow).where(TaskRow.project_id == project_id)).all()
        )
        texts = [
            render(db, step_id, StepInput()),
            render(db, plan_id, StepInput()),
            render(db, validate_id, StepInput()),
        ]
    for text in texts:
        tasks = section(text, "Tasks").rstrip("\n").split("\n")
        assert len(tasks) == count
        assert "Intake." not in "\n".join(tasks)


def test_context_project_step_has_no_task(engine, router):
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        step_id = start_step(db, router, project_id, breakdown=True)
        text = render(db, step_id, StepInput(breakdown=True))
    assert "Attend plan Steps" in section(text, "Project goal")
    assert "this Task" not in text.replace("## This Task", "")
    assert "$ROBOT_OUTCOME_PATH" in section(text, "Outcome contract")
    assert "plan_change" in section(text, "Outcome contract")


def test_outcome_contract_edit_op_carries_both_fields(engine, router):
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        step_id = start_step(db, router, project_id)
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    assert '"op": "edit", "task_id": 12, "title": "..." | null' in contract
    assert '"description": "..." | null' in contract


def test_outcome_contract_depends_on_kind(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "validate")
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    assert "verdict" in contract
    assert "plan_change" not in contract


def test_validate_contract_renders_every_review_shape(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "validate")
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    for shape in ("findings", "deferred", "dropped", "flags", "report"):
        assert shape in contract, shape
    # The Finding shape is named once and explained under the outcome.
    assert contract.count("FINDING is:") == 1
    for field in ("evidence", "fix", "problem", '"line": 12'):
        assert field in contract, field
    assert '"steer": false' in contract
    assert "not_checked" in contract
    assert '"exit_code": 0' in contract
    assert "a pass needs exit 0" in contract


@pytest.mark.parametrize("kind", ["validate", "review"])
def test_a_review_contract_asks_for_bare_lens_names(engine, router, kind):
    """A note after a lens's name fails the outcome, so the contract forbids it."""
    with transaction(engine) as db:
        project_id, second, _ = setup(db, router)
        task_id = second if kind == "validate" else None
        step_id = start_step(db, router, project_id, task_id, kind=kind)
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    assert '"lenses": [LENS]' in contract
    legend = contract[contract.index("LENS is") :]
    for lens in get_args(Lens.__value__):
        assert f'"{lens}"' in legend, lens
    assert "bare name" in legend


def test_an_execute_contract_names_no_finding_shape(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "execute")
        text = render(db, step_id, StepInput())
    assert "FINDING is:" not in section(text, "Outcome contract")


def test_an_input_finding_renders_with_its_evidence_and_fix(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "execute")
        text = render(db, step_id, StepInput(findings=[finding("No test")]))
    rendered = section(text, "Input")
    assert "[t:r1:1] tests · a.py:3 — No test" in rendered
    assert "evidence: a.py:3 asserts nothing" in rendered
    assert "fix: Assert the behaviour" in rendered


def test_a_plan_step_input_shows_each_recommendation_with_its_id_and_fix(
    engine, router
):
    recommendations = [
        Recommendation(
            id="1:1",
            kind="change",
            problem="A duplicated helper",
            evidence="a.py and b.py",
            fix="Share one",
            path="a.py",
            line=3,
        ),
        Recommendation(
            id="flag:1",
            kind="pitfall",
            problem="A flag of the review",
            evidence="why it matters",
            fix="Add this entry",
        ),
    ]
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        step_id = start_step(db, router, project_id)
        text = render(db, step_id, StepInput(recommendations=recommendations))
    rendered = section(text, "Input")
    assert "- recommendations (from the Project review):" in rendered
    assert "[1:1] change · a.py:3 — A duplicated helper" in rendered
    assert "fix: Share one" in rendered
    assert "[flag:1] pitfall — A flag of the review" in rendered
    assert "evidence: why it matters" in rendered
    assert "pitfalls (entries" not in rendered


def prompt_names(db, step_id, workdir=WORKDIR, outcome=OUTCOME_PATH):
    step = db.get_one(StepRow, step_id)
    spec = DevelopmentSessions().spec(db, step, workdir, outcome)
    return [path.name for path in spec.system_prompt_files], spec


def test_prompt_file_choice(engine, router, tmp_path):
    work, outcome = base_repo(tmp_path / "work"), tmp_path / "outcome.json"
    with transaction(engine) as db:
        project_id, second, _ = setup(db, router)
        project_plan = start_step(db, router, project_id)
        project_design = start_step(db, router, project_id, kind="design")
        task_plan = start_step(db, router, project_id, second, kind="plan")
        execute = start_step(db, router, project_id, second, kind="execute")
        validate = start_step(db, router, project_id, second, kind="validate")
        names = {
            label: prompt_names(db, step_id, work, outcome)[0]
            for label, step_id in {
                "project_design": project_design,
                "project_plan": project_plan,
                "task_plan": task_plan,
                "execute": execute,
                "validate": validate,
            }.items()
        }
    assert names == {
        "project_design": ["common.md", "project-design.md"],
        "project_plan": ["common.md", "project-plan.md"],
        "task_plan": ["common.md", "plan.md"],
        "execute": ["common.md", "execute.md"],
        "validate": ["AGENTS.md", "common.md", "validate.md"],
    }


def test_spec_name_cwd_and_prompt_files_exist(engine, router):
    with transaction(engine) as db:
        project_id, _, step_id = setup(db, router)
        project_step = start_step(db, router, project_id)
        _, spec = prompt_names(db, step_id)
        _, project_spec = prompt_names(db, project_step)
    assert spec.name == f"attended/2/execute-{step_id}"
    assert project_spec.name == f"attended/project/plan-{project_step}"
    assert spec.cwd == WORKDIR
    assert spec.env == {}
    assert "$ROBOT_OUTCOME_PATH" in spec.prompt
    assert all(path.is_file() for path in spec.system_prompt_files)


PROMPTS = Path(__file__).resolve().parents[1] / "development" / "prompts"


def test_common_prompt_has_the_rules():
    text = (PROMPTS / "common.md").read_text()
    for expected in (
        "$ROBOT_OUTCOME_PATH",
        "last act",
        "<!-- robot-agent -->",
        "unattended",
        "needs_input",
        "never merge",
        "worktree",
        "concise",
    ):
        assert expected.lower() in text.lower()


STEP_SKILL_OF = {
    "project-design.md": "project-design",
    "project-plan.md": "project-design-plan",
    "design.md": "task-design",
    "plan.md": "task-design-plan",
    "execute.md": "execute",
    "validate.md": "validate",
    "project-review.md": "validate",
    "manage.md": "manage",
    "spike.md": "spike",
}


def test_each_kind_prompt_names_its_step_skill_first():
    assert {p.name for p in PROMPTS.glob("*.md")} == {"common.md", *STEP_SKILL_OF}
    for name, skill in STEP_SKILL_OF.items():
        text = (PROMPTS / name).read_text()
        assert f"Load the `{skill}` Skill first" in text, name
        assert (SKILLS / skill / "SKILL.md").is_file(), skill


def test_kind_prompts_do_not_restate_the_rules():
    """What a Skill or the outcome contract says is not said again here."""
    for name in STEP_SKILL_OF:
        text = (PROMPTS / name).read_text()
        for restated in (
            "gh pr create",
            "gh pr diff",
            "platform/check",
            "new:<i>",
            "null if unchanged",
            "never omit",
            '"ops": []',
            "## Task <position>",
            "### Plan",
            "one PR",
            "Ready Tasks",
            "Your context holds",
            "ask for a spike",
        ):
            assert restated not in text, (name, restated)
        assert len(text.splitlines()) <= 8, name


def test_the_contract_states_the_plan_change_rules_the_prompt_dropped():
    assert 'never omit it; "no change" is {"ops": []}' in KIND_SHAPES["project-plan"]
    assert "both keys, null if unchanged" in KIND_SHAPES["project-plan"]


def test_the_contract_says_where_feedback_is_answered_since_answers_reject_it():
    """An answer to the owner's feedback failed Step 14338: it has no item id."""
    assert "feedback, merge_error, guidance and qa have no id" in KIND_SHAPES["execute"]
    assert "answer them in the summary" in KIND_SHAPES["execute"]


SKILLS = Path(__file__).resolve().parents[1] / "skills"


def test_every_rule_moved_out_of_a_prompt_lives_in_a_skill():
    """Each phrase a prompt no longer carries, in the Skill that now holds it."""
    moved = {
        "giving-review": [
            "part of the spec",
            "never report it as unplanned or unrelated",
            "removed, reverted or weakened",
            "the owner wins",
            "a failing check is a failing verdict",
            "has no plan document",
            "platform/check deep",
            "pitfall entry",
        ],
        "receiving-review": [
            "never outranks the owner",
            "keep the owner's change",
            "collect every item",
            "answer every item",
        ],
        "validate": ["the summary goes into the note"],
        "cleanup": ["known pitfalls"],
        "verification": ["platform/check"],
        "pull-request": ["gh pr create --draft --base"],
        "test-first": ["write one failing test"],
    }
    for skill, phrases in moved.items():
        text = (SKILLS / skill / "SKILL.md").read_text().lower()
        for phrase in phrases:
            assert phrase.lower() in text, (skill, phrase)


def test_revised_title_and_goal_reach_context_and_plan_note(engine, router):
    with transaction(engine) as db:
        project_id, _, step_id = setup(db, router)
        router.submit(
            db,
            ProjectReviseRequested(
                project_id=project_id, title="Renamed", goal="A fresh goal"
            ),
            FactContext(principal="owner"),
        )
        text = render(db, step_id, StepInput(feedback="x"))
        project = db.get_one(ProjectRow, project_id)
        change = ProjectPlanChangeRequested(
            project_id=project_id,
            step_id=step_id,
            change=PlanChange(),
            summary="s",
            breakdown=False,
        )
        note = notes.project_plan_note(project, [], 1, change)
    assert section(text, "Project goal").strip() == "A fresh goal"
    assert note.title == "Proposed plan change"


def ledger_of(dev, task_id):
    """The context the Task's latest Step carries, ledger and all."""
    sessions = dev.services.apps["development"].runtime.sessions
    work = base_repo(dev.tmp_path / "work")
    with dev.tx() as db:
        step = db.get_one(StepRow, dev.latest_step(task_id).id)
        return sessions.spec(db, step, work, dev.tmp_path / "outcome.json").prompt


def test_a_task_with_no_earlier_round_renders_no_ledger(dev):
    task_id, _number = dev.task_validating()

    assert "## Review ledger" not in ledger_of(dev, task_id)


def test_two_rounds_render_in_order_joined_by_finding_id(dev):
    task_id, number = dev.task_validating()
    first = finding("No test", finding_id="t:r1:1")
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", [first]))
    dev.drive()
    execute_step = dev.latest_step(task_id)
    dev.finish_step(
        execute_step.id,
        ExecuteOutcome(
            status="done",
            summary="Fixed it",
            pr_number=number,
            pr_url=f"https://github.com/{REPO}/pull/{number}",
            answers=[
                Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0"),
            ],
        ),
    )
    dev.drive()
    second = finding("Still thin", finding_id="t:r2:1")
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Round 2",
            verdict="fail",
            findings=[second],
            deferred=[finding("A near-duplicate helper", finding_id="t:r2:2")],
            dropped=[
                Dropped(
                    lens="correctness",
                    path="a.py",
                    claim="off by one",
                    reason="the loop is exclusive",
                )
            ],
            report=report(),
        ),
    )
    dev.drive()
    dev.manage(
        dev.task(task_id).project_id, "execute", "A hint.", guidance="Add a test"
    )

    ledger = section(ledger_of(dev, task_id), "Review ledger")
    assert ledger.index("[t:r1:1]") < ledger.index("[t:r2:1]")
    # Round 1's finding carries the answer execute gave it.
    assert "answered fixed: 4e1c2a0" in ledger
    assert "evidence: a.py:3 asserts nothing" in ledger
    assert "- deferred: [t:r2:2] tests · a.py:3 — A near-duplicate helper" in ledger
    assert (
        "- dropped: correctness · a.py claimed 'off by one' — "
        "refuted: the loop is exclusive"
    ) in ledger


def test_only_a_reviewing_step_carries_the_ledger(engine, router):
    assert set(LEDGER_KINDS) == {"validate", "execute", "review"}
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "plan")
        text = render(db, step_id, StepInput())
    assert "## Review ledger" not in text


@pytest.mark.parametrize(
    "kind", ["project-plan", "plan", "execute", "validate", "review"]
)
def test_every_contract_shows_flags_and_a_stop(kind):
    step = StepRow(task_id=None if kind == "project-plan" else 1, kind=kind)
    contract = _contract(step)
    assert '"flags"' in contract
    assert "what is done so far" in contract
    assert "the one answer needed" in contract


def test_a_spike_step_sees_its_question_and_asker(engine, router):
    ask = SpikeAsk(question="Does A hold?", asked_by=7)
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "spike", spike=ask.model_dump())
        text = render(db, step_id, StepInput(spike=ask))
    assert "Does A hold?" in section(text, "Spike")
    assert "Step 7" in section(text, "Spike")
    contract = section(text, "Outcome contract")
    assert '"answered"' in contract
    assert "pr_number" not in contract


def test_a_rerun_planning_step_sees_the_spike_results(engine, router):
    result = SpikeResult(
        question="Does A hold?", answered=True, conclusion="Yes", evidence=["ran it"]
    )
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "design")
        text = render(db, step_id, StepInput(spike_results=[result]))
    shown = section(text, "Spike results")
    for wanted in ("Does A hold?", "yes", "Yes", "ran it"):
        assert wanted in shown
    assert text.index("## Spike results") < text.index("## Outcome contract")


def test_only_a_task_planning_step_may_ask_for_spikes(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        (task_id,) = add_tasks(db, router, project_id, "One")
        task_step = start_step(db, router, project_id, task_id, kind="design")
        project_step = start_step(db, router, project_id, kind="design")
        task_text = render(db, task_step, StepInput())
        project_text = render(db, project_step, StepInput())
    assert '"spikes"' in section(task_text, "Outcome contract")
    assert '"spikes"' not in section(project_text, "Outcome contract")


def test_the_review_prompt_names_the_review():
    assert "Project review" in (PROMPTS / "project-review.md").read_text()


def test_context_tells_a_project_plan_step_that_the_project_is_done(engine, router):
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        plan = start_step(db, router, project_id)
        validate = start_step(db, router, project_id, kind="review")
        active_text = render(db, plan, StepInput())
        db.get_one(ProjectRow, project_id).state = "done"
        done_plan = render(db, plan, StepInput())
        done_validate = render(db, validate, StepInput())
    assert "## Project state" not in active_text
    assert "reopens it" in section(done_plan, "Project state")
    assert "## Project state" not in done_validate
