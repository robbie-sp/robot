# Named `test_development_steps.py`, not `test_steps.py`: test directories have no
# `__init__.py`, so `platform/tests/work/test_steps.py` would share the basename
# and pytest would fail collection with "import file mismatch".
import asyncio
import os
from pathlib import Path

import pytest
import yaml
from fakes.memory_github import MemoryGitHub
from manager_support import (
    DEFAULT_TEXT,
    FULL_CHECK,
    REPO,
    base_repo,
    finding,
    git,
    report,
    validate_done,
)
from pydantic import JsonValue, ValidationError
from work_support import add_tasks, create_project, start_step

from core.db import transaction, writing_as
from core.tools.github import GitHubError
from core.work import StepRow, TaskRow
from core.work.sessions.app import OutcomeInvalid, SessionSpec, WorkdirFailed
from core.work.sessions.harness.profile import ExtensionNotFound, check_extensions
from core.work.sessions.setup import run_setup
from development import steps
from development.config import DevelopmentConfig
from development.models import DevProjectRow, DevTaskRow
from development.outcomes import (
    DocumentOutcome,
    ExecuteOutcome,
    ProjectPlanOutcome,
    ValidateOutcome,
)
from development.steps import (
    PROMPTS_DIR,
    QA,
    CommentRef,
    DevelopmentSessions,
    FlagRef,
    StepInput,
    _prompt_kind,
)

COMMENT = {"item_id": "c1", "author": "a", "body": "b", "url": "u"}


def done(**fields):
    return {"status": "done", "summary": "ok"} | fields


def sessions_of(dev):
    sessions = dev.services.apps["development"].runtime.sessions
    assert isinstance(sessions, DevelopmentSessions)
    return sessions


# StepInput


def test_step_input_defaults():
    inp = StepInput()
    assert inp.feedback is None
    assert inp.owner_text is None
    assert inp.flag is None
    assert inp.merge_error is None
    assert inp.guidance is None
    assert inp.comments == []
    assert inp.findings == []
    assert inp.qa == []
    assert inp.owner_asked is False
    assert inp.breakdown is False


def test_step_input_round_trip_with_comments_qa_and_findings():
    inp = StepInput(
        feedback="f",
        comments=[CommentRef(**COMMENT), CommentRef(**COMMENT, path="a.py", line=4)],
        findings=[finding("one"), finding("two", finding_id="t:r1:2")],
        qa=[QA(question="q", answer="a")],
        owner_asked=True,
    )
    data = inp.to_json()
    assert [f.problem for f in StepInput.from_json(data).findings] == ["one", "two"]
    assert StepInput.from_json(data) == inp


def test_step_input_round_trips_a_flag_and_loads_an_old_row_without_one():
    inp = StepInput(owner_text="yes", flag=FlagRef(title="t", body="b"))
    assert StepInput.from_json(inp.to_json()) == inp
    old: dict[str, JsonValue] = {"owner_text": "old text", "owner_asked": True}
    assert StepInput.from_json(old).flag is None


def test_comment_path_and_line_default_to_none():
    comment = CommentRef(**COMMENT)
    assert (comment.path, comment.line) == (None, None)


@pytest.mark.parametrize(
    "build",
    [
        lambda: StepInput.model_validate({"bogus": 1}),
        lambda: StepInput.from_json({"bogus": 1}),
        lambda: CommentRef.model_validate(COMMENT | {"bogus": 1}),
        lambda: QA.model_validate({"question": "q", "answer": "a", "bogus": 1}),
    ],
)
def test_unknown_keys_are_rejected(build):
    with pytest.raises(ValidationError):
        build()


def test_nested_unknown_key_is_rejected():
    with pytest.raises(ValidationError):
        StepInput.from_json({"qa": [{"question": "q", "answer": "a", "x": 1}]})


# _prompt_kind


def step_row(kind):
    return StepRow(kind=kind)


def task_row(task_type):
    return TaskRow(task_type=task_type)


@pytest.mark.parametrize(
    ("kind", "task_type", "expected"),
    [
        ("design", None, "project-design"),
        ("plan", None, "project-plan"),
        ("execute", None, "project-plan"),
        ("plan", "build", "plan"),
        ("execute", "build", "execute"),
        ("review", None, "project-review"),
        ("validate", "build", "validate"),
        ("manage", None, "manage"),
    ],
)
def test_prompt_kind(kind, task_type, expected):
    task = None if task_type is None else task_row(task_type)
    name = _prompt_kind(step_row(kind), task)
    assert name == expected
    assert (PROMPTS_DIR / f"{name}.md").is_file()
    assert (PROMPTS_DIR / "common.md").is_file()


def test_every_manifest_step_kind_has_a_skill_list():
    manifest = yaml.safe_load((Path(__file__).parents[1] / "manifest.yaml").read_text())
    build = manifest["task_types"]["build"]
    rows = [(step_row(kind), None) for kind in manifest["project_steps"]]
    rows += [(step_row(kind), task_row("build")) for kind in build["steps"]]
    for step, task in rows:
        assert _prompt_kind(step, task) in steps.STEP_SKILLS, step.kind


# spec


def test_spec_for_a_project_step(dev, tmp_path):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)
    workdir = tmp_path / "wd"
    workdir.mkdir()
    with dev.tx() as db:
        spec = sessions_of(dev).spec(db, step, workdir, tmp_path / "out.json")
        slug = db.get_one(DevProjectRow, project_id).slug
    assert spec.cwd == workdir
    assert spec.skills == steps.step_skills("project-plan")
    assert spec.name == f"{slug}/project/plan-{step.id}"
    assert spec.system_prompt_files == [
        PROMPTS_DIR / "common.md",
        PROMPTS_DIR / "project-plan.md",
    ]
    assert DEFAULT_TEXT.splitlines()[0] in spec.prompt


def test_spec_for_a_task_step_includes_input(dev, tmp_path):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    with dev.tx() as db:
        db.get_one(StepRow, step.id).input = StepInput(
            feedback="please tighten the tests"
        ).to_json()
    with dev.tx() as db:
        step = db.get_one(StepRow, step.id)
        task = db.get_one(TaskRow, task_id)
        slug = db.get_one(DevProjectRow, step.project_id).slug
        spec = sessions_of(dev).spec(db, step, tmp_path, tmp_path / "out.json")
        position = task.position
    assert spec.name == f"{slug}/{position}/execute-{step.id}"
    assert spec.system_prompt_files[1] == PROMPTS_DIR / "execute.md"
    assert "please tighten the tests" in spec.prompt
    assert spec.cwd == tmp_path


AGENTS_DIR = Path(__file__).resolve().parents[1] / "agents"
SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills"


def assert_given_the_lens_agents(spec, workdir, run):
    agents = Path(spec.env["PI_SUBAGENT_EXTRA_AGENT_DIRS"])
    # Copies made for this Step, which the branch under review cannot change.
    assert agents == run / "agents"
    assert not agents.is_relative_to(workdir)
    assert str(agents) in spec.setup
    assert {p.name for p in agents.iterdir()} == {
        p.name for p in AGENTS_DIR.glob("*.md")
    }
    for source in AGENTS_DIR.glob("*.md"):
        text = (agents / source.name).read_text()
        # Found from the copy's new home, and ending with the base branch's rules.
        assert text.startswith(source.read_text().replace("../skills", str(SKILLS_DIR)))
        assert text.endswith("base rules\n")
    assert "`async: false`" in spec.prompt


def test_a_reviewing_step_is_given_the_lens_agents(dev, tmp_path):
    task_id, _number = dev.task_validating()
    validate = dev.latest_step(task_id)
    assert validate.kind == "validate"
    work = base_repo(tmp_path / "work")
    with dev.tx() as db:
        spec = sessions_of(dev).spec(db, validate, work, tmp_path / "out.json")

    assert_given_the_lens_agents(spec, work, tmp_path)


def test_a_project_review_step_is_given_the_lens_agents(dev, tmp_path):
    step = dev.latest_project_step(dev.project_at_review())
    assert step.kind == "review"
    work = base_repo(tmp_path / "work")
    with dev.tx() as db:
        spec = sessions_of(dev).spec(db, step, work, tmp_path / "out.json")

    assert_given_the_lens_agents(spec, work, tmp_path)


def task_step(db, router, kind: str) -> StepRow:
    """A `kind` Step of a new Project's one Task."""
    project_id = create_project(db, router, repo=REPO)
    (task_id,) = add_tasks(db, router, project_id, "One")
    with writing_as(db, "development"):
        db.get_one(DevTaskRow, task_id).branch = "task/one"
    return db.get_one(StepRow, start_step(db, router, project_id, task_id, kind=kind))


def project_review_step(db, router) -> StepRow:
    project_id = create_project(db, router, repo=REPO)
    return db.get_one(StepRow, start_step(db, router, project_id, kind="review"))


def commit_agents(work: Path, text: str) -> None:
    (work / "AGENTS.md").write_text(text)
    git(work, "commit", "--quiet", "-am", "branch")


@pytest.mark.parametrize(
    ("make_step", "prompt"),
    [
        (lambda db, router: task_step(db, router, "validate"), "validate.md"),
        (project_review_step, "project-review.md"),
    ],
)
def test_a_reviewing_session_is_untrusted_and_reads_the_base_agents(
    engine, router, tmp_path, make_step, prompt
):
    work = base_repo(tmp_path / "work")
    commit_agents(work, "branch rules\n")
    run = tmp_path / "run"
    run.mkdir()
    sessions = DevelopmentSessions(github=MemoryGitHub().tool(tmp_path / "runtime"))
    with transaction(engine) as db:
        spec = sessions.spec(db, make_step(db, router), work, run / "outcome.json")

    assert spec.trusted is False
    assert spec.system_prompt_files == [
        run / "AGENTS.md",
        PROMPTS_DIR / "common.md",
        PROMPTS_DIR / prompt,
    ]
    assert (run / "AGENTS.md").read_text() == "base rules\n"
    lens = (run / "agents" / "documents.md").read_text()
    assert "base rules" in lens
    assert "branch rules" not in lens


def test_a_base_agents_md_that_is_a_symlink_gives_the_files_text(
    engine, router, tmp_path
):
    work = base_repo(tmp_path / "work")
    (work / "docs").mkdir()
    (work / "AGENTS.md").rename(work / "docs" / "rules.md")
    (work / "AGENTS.md").symlink_to("docs/rules.md")
    git(work, "add", "-A")
    git(work, "commit", "--quiet", "-m", "link")
    git(work, "update-ref", "refs/remotes/origin/main", "HEAD")
    with transaction(engine) as db:
        spec = DevelopmentSessions().spec(
            db, task_step(db, router, "validate"), work, tmp_path / "outcome.json"
        )

    assert spec.system_prompt_files[0].read_text() == "base rules\n"


def test_a_base_without_agents_md_fails_the_spec(engine, router, tmp_path):
    work = base_repo(tmp_path / "work")
    git(work, "rm", "--quiet", "AGENTS.md")
    git(work, "commit", "--quiet", "-m", "gone")
    git(work, "update-ref", "refs/remotes/origin/main", "HEAD")
    # The branch's own copy is no substitute.
    (work / "AGENTS.md").write_text("branch rules\n")
    with (
        transaction(engine) as db,
        pytest.raises(ValueError, match=r"origin/main has no readable AGENTS\.md"),
    ):
        DevelopmentSessions().spec(
            db, task_step(db, router, "validate"), work, tmp_path / "outcome.json"
        )


def test_a_stacked_task_still_reads_the_projects_base_agents(engine, router, tmp_path):
    work = base_repo(tmp_path / "work")
    commit_agents(work, "rules of the branch beneath\n")
    git(work, "update-ref", "refs/remotes/origin/task/one", "HEAD")
    with transaction(engine) as db:
        project_id = create_project(db, router, repo=REPO)
        one, two = add_tasks(db, router, project_id, "One", "Two")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, one).branch = "task/one"
            stacked = db.get_one(DevTaskRow, two)
            stacked.branch, stacked.base_task_id = "task/two", one
        step = db.get_one(
            StepRow, start_step(db, router, project_id, two, kind="validate")
        )
        spec = DevelopmentSessions().spec(db, step, work, tmp_path / "outcome.json")

    assert spec.system_prompt_files[0].read_text() == "base rules\n"


def test_an_execute_session_stays_trusted(engine, router, tmp_path):
    with transaction(engine) as db:
        spec = DevelopmentSessions().spec(
            db,
            task_step(db, router, "execute"),
            tmp_path,
            tmp_path / "outcome.json",
        )

    assert spec.trusted is True
    assert spec.system_prompt_files == [
        PROMPTS_DIR / "common.md",
        PROMPTS_DIR / "execute.md",
    ]


def validate_spec_with_setup(
    engine, router, tmp_path: Path, setup: list[str]
) -> SessionSpec:
    """The spec of a validate Step in a repository set up by `setup`."""
    config = DevelopmentConfig(repos=[REPO], setup={REPO: setup} if setup else {})
    with transaction(engine) as db:
        project_id = create_project(db, router, repo=REPO)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        work = base_repo(tmp_path / "work")
        outcome = tmp_path / "outcome.json"
        return DevelopmentSessions(config).spec(db, step, work, outcome)


def set_up(spec: SessionSpec, tmp_path: Path) -> str | None:
    """Run the spec's setup as Core does, in a worktree of its own."""
    worktree = tmp_path / "worktree"
    (worktree / ".git").mkdir(parents=True)
    home = tmp_path / "home"
    home.mkdir()
    env = {"PATH": os.environ["PATH"], "HOME": str(home)} | spec.env
    return asyncio.run(
        run_setup(spec.setup, worktree, env, tmp_path / "setup.log", timeout_s=60)
    )


# Output longer than the tail of a failed setup that Core keeps.
NOISE = "printf '%03000d\\n' 0"
BRANCH_REFINEMENT = (
    "mkdir -p .pi/subagents/refinements && "
    "echo x > .pi/subagents/refinements/security.md"
)
BRANCH_WATCHDOG = (
    "mkdir .pi && "
    """echo '{"subagents": {"watchdog": {"enabled": true}}}' > .pi/settings.json"""
)
BRANCH_SCHEDULES = "mkdir -p .pi/subagents/schedules"


@pytest.mark.parametrize("setup", [[], ["sh", "-c", f"{NOISE}; touch marker"]])
def test_a_reviewing_setup_passes_after_the_repos_setup(
    engine, router, tmp_path, setup
):
    spec = validate_spec_with_setup(engine, router, tmp_path, setup)

    assert set_up(spec, tmp_path) is None
    assert (tmp_path / "worktree" / "marker").exists() == bool(setup)


@pytest.mark.parametrize(
    ("command", "line"),
    [
        (f"{NOISE}; {BRANCH_REFINEMENT}", "lens security:"),
        (BRANCH_WATCHDOG, "watchdog:"),
        (BRANCH_SCHEDULES, "schedules:"),
    ],
)
def test_a_reviewing_setup_checks_the_lenses_after_the_repos_setup(
    engine, router, tmp_path, command, line
):
    spec = validate_spec_with_setup(engine, router, tmp_path, ["sh", "-c", command])

    error = set_up(spec, tmp_path)

    assert error is not None
    assert f"\n{line}" in error


def test_a_failed_repo_setup_runs_no_lens_check(engine, router, tmp_path):
    spec = validate_spec_with_setup(engine, router, tmp_path, ["false"])

    error = set_up(spec, tmp_path)

    assert error is not None
    assert "exited with code 1" in error
    assert "\nlens " not in error


def test_the_project_review_step_runs_deep_with_the_subagent_extension(dev, tmp_path):
    project_id = dev.project_at_review()
    step = dev.latest_project_step(project_id)
    assert (step.kind, step.task_id) == ("review", None)
    work = base_repo(tmp_path / "work")
    with dev.tx() as db:
        spec = sessions_of(dev).spec(db, step, work, tmp_path / "out.json")
    assert spec.system_prompt_files[2] == PROMPTS_DIR / "project-review.md"
    assert spec.extensions == [steps.EXTENSIONS_DIR / "pi-subagents"]
    assert "- mode: deep" in spec.prompt
    assert "- lenses: all seven" in spec.prompt


# parse_outcome


def test_parse_outcome_picks_model_by_step(dev):
    project_id = dev.new_project()
    project_step = dev.latest_project_step(project_id)
    sessions = sessions_of(dev)
    with dev.tx() as db:
        parsed = sessions.parse_outcome(db, project_step, done(plan_change={"ops": []}))
        assert type(parsed) is ProjectPlanOutcome
        with pytest.raises(OutcomeInvalid):
            sessions.parse_outcome(db, project_step, done())
        with pytest.raises(OutcomeInvalid):
            sessions.parse_outcome(db, project_step, "not an object")


def test_parse_outcome_refuses_spikes_from_a_project_design_step(dev):
    project_id = dev.project_at_design_gate()
    step = next(s for s in dev.project_steps(project_id) if s.kind == "design")
    asking = {"status": "needs_input", "summary": "s", "spikes": ["a?"]}
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match="spikes"):
        sessions_of(dev).parse_outcome(db, step, asking)


def test_parse_outcome_for_a_task_plan_step_needs_its_document(dev):
    project_id = dev.project_with_tasks("One")
    step = dev.latest_step(dev.build_tasks(project_id)[0].id)
    sessions = sessions_of(dev)
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match="no Session"):
        sessions.parse_outcome(db, step, done())
    dev.write_document(step.id, "")
    with dev.tx() as db:
        with pytest.raises(OutcomeInvalid, match=r"document\.md"):
            sessions.parse_outcome(db, step, done())
        assert (
            type(
                sessions.parse_outcome(
                    db, step, done(status="needs_input", question="Q")
                )
            )
            is DocumentOutcome
        )
    dev.write_document(step.id, "## One")
    with dev.tx() as db:
        parsed = sessions.parse_outcome(db, step, done())
        assert type(parsed) is DocumentOutcome
        assert parsed.document == "## One"


def test_parse_outcome_for_a_project_design_step_needs_its_document(dev):
    project_id = dev.project_designing()
    step = dev.latest_project_step(project_id)
    sessions = sessions_of(dev)
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match="no Session"):
        sessions.parse_outcome(db, step, done())
    dev.write_document(step.id, "")
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match=r"document\.md"):
        sessions.parse_outcome(db, step, done())
    dev.write_document(step.id, "## Design")
    with dev.tx() as db:
        parsed = sessions.parse_outcome(db, step, done())
        assert type(parsed) is DocumentOutcome
        assert parsed.document == "## Design"


def test_the_document_directory_is_set_for_a_project_design_step_only(dev, tmp_path):
    project_id = dev.project_designing()
    design = dev.latest_project_step(project_id)
    outcome = tmp_path / "run" / "outcome.json"
    outcome.parent.mkdir()
    sessions = sessions_of(dev)
    with dev.tx() as db:
        spec = sessions.spec(db, design, tmp_path, outcome)
    assert spec.env["ROBOT_DOCUMENT_DIR"] == str(outcome.parent / "document")
    assert [p.name for p in spec.system_prompt_files] == [
        "common.md",
        "project-design.md",
    ]
    dev.finish_step(design.id, DocumentOutcome(status="done", summary="s"))
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    with dev.tx() as db:
        spec = sessions.spec(db, dev.latest_project_step(project_id), tmp_path, outcome)
    assert "ROBOT_DOCUMENT_DIR" not in spec.env


def test_parse_outcome_for_a_validate_step(dev):
    task_id, _ = dev.task_validating()
    step = dev.latest_step(task_id)
    with dev.tx() as db:
        parsed = sessions_of(dev).parse_outcome(
            db,
            step,
            done(
                verdict="pass",
                report=report().model_dump(),
                check=FULL_CHECK.model_dump(),
            ),
        )
        assert type(parsed) is ValidateOutcome


def test_a_pass_on_a_failing_check_is_an_invalid_outcome(dev):
    """The Step fails, so it is retried and then goes to the owner."""
    task_id, _ = dev.task_validating()
    step = dev.latest_step(task_id)
    failing = FULL_CHECK.model_copy(update={"exit_code": 1})
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match="exit 0"):
        sessions_of(dev).parse_outcome(
            db,
            step,
            done(
                verdict="pass",
                report=report().model_dump(),
                check=failing.model_dump(),
            ),
        )


def test_project_plan_errors_are_joined(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)
    bad = {
        "ops": [
            {"op": "edit", "task_id": 9999, "title": "x", "description": None},
            {"op": "abandon", "task_id": 9998, "reason": "r"},
        ]
    }
    with dev.tx() as db, pytest.raises(OutcomeInvalid) as raised:
        sessions_of(dev).parse_outcome(db, step, done(plan_change=bad))
    assert str(raised.value) == (
        f"op 0: task 9999 is not a task of project {project_id}; "
        f"op 1: task 9998 is not a task of project {project_id}"
    )


def test_failed_or_prless_execute_outcome_skips_github_check(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    sessions = DevelopmentSessions(github=None)
    with dev.tx() as db:
        failed = sessions.parse_outcome(
            db, step, {"status": "failed", "summary": "s", "error": "e", "pr_number": 5}
        )
        assert isinstance(failed, ExecuteOutcome)
        assert failed.pr_url is None
        asked = sessions.parse_outcome(
            db, step, {"status": "needs_input", "summary": "s", "question": "q"}
        )
        assert isinstance(asked, ExecuteOutcome)
        assert asked.pr_url is None


def test_done_execute_outcome_without_github_tool_is_a_runtime_error(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    with dev.tx() as db, pytest.raises(RuntimeError, match="no GitHub Tool"):
        DevelopmentSessions(github=None).parse_outcome(db, step, done(pr_number=1))


def test_open_pr_url_rejects_closed_other_branch_and_missing(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    branch = dev.get(DevTaskRow, task_id).branch
    number = dev.open_pr(task_id, {"a.txt": "a"})
    sessions = sessions_of(dev)
    with dev.tx() as db:
        url = sessions._open_pr_url(db, step, number)
        assert url.endswith(f"/pull/{number}")
        with pytest.raises(
            OutcomeInvalid, match=f"PR #99 not found on branch {branch}"
        ):
            sessions._open_pr_url(db, step, 99)
    dev.github.close_on_github(dev.get(DevProjectRow, step.project_id).repo, number)
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match="is closed"):
        sessions._open_pr_url(db, step, number)


def test_open_pr_url_without_github_is_a_runtime_error(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    with dev.tx() as db, pytest.raises(RuntimeError):
        DevelopmentSessions()._open_pr_url(db, step, 1)


# prepare_workdir


@pytest.mark.real_git
def test_prepare_workdir_for_a_project_step(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)
    path = sessions_of(dev).prepare_workdir(dev.services, step.id)
    assert (
        path == dev.services.config.runtime_dir / "worktrees" / f"project-{project_id}"
    )
    assert (path / "README.md").read_text() == "hello\n"


@pytest.mark.real_git
def test_prepare_workdir_for_a_task_step(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    path = sessions_of(dev).prepare_workdir(dev.services, step.id)
    assert path == dev.services.config.runtime_dir / "worktrees" / str(task_id)
    assert path.is_dir()


def test_prepare_workdir_without_a_branch_is_a_value_error(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    with dev.tx() as db, writing_as(db, "development"):
        db.get_one(DevTaskRow, task_id).branch = None
    with pytest.raises(ValueError, match=f"task {task_id} has a Step but no branch"):
        sessions_of(dev).prepare_workdir(dev.services, step.id)


def test_prepare_workdir_github_error_is_workdir_failed(dev, monkeypatch):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)

    def fail(*_args, **_kwargs):
        msg = "clone exploded"
        raise GitHubError(msg)

    monkeypatch.setattr(dev.services.github, "ensure_worktree", fail)
    with pytest.raises(WorkdirFailed, match="clone exploded"):
        sessions_of(dev).prepare_workdir(dev.services, step.id)


def test_step_extensions_resolve_from_the_package_not_the_worktree(monkeypatch):
    monkeypatch.setitem(steps.STEP_EXTENSIONS, "validate", ["pi-subagents"])

    paths = steps.step_extensions("validate")

    assert paths == [steps.EXTENSIONS_DIR / "pi-subagents"]
    assert paths[0].is_relative_to(Path(steps.__file__).resolve().parents[1])
    assert steps.step_extensions("execute") == []


def test_a_missing_node_modules_is_a_clear_profile_error(monkeypatch):
    monkeypatch.setattr(
        steps, "EXTENSIONS_DIR", Path("/nonexistent/extensions/node_modules")
    )
    monkeypatch.setitem(steps.STEP_EXTENSIONS, "validate", ["pi-subagents"])

    with pytest.raises(ExtensionNotFound, match="'pi-subagents' not found at"):
        check_extensions(steps.step_extensions("validate"))


def execute_after_failed_validate(dev, findings):
    """The execute Step the Manager starts with a failed validate's findings."""
    task_id, number = dev.task_validating()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", findings))
    dev.drive()
    return dev.latest_step(task_id), number


def test_a_failed_validate_hands_its_findings_to_execute_intact(dev):
    raised = finding("No test")
    step, _number = execute_after_failed_validate(dev, [raised])

    assert StepInput.from_json(step.input).findings == [raised]


def test_a_done_execute_must_answer_every_input_finding(dev):
    step, number = execute_after_failed_validate(dev, [finding("No test")])

    with dev.tx() as db:
        with pytest.raises(OutcomeInvalid, match="leaves t:r1:1 unanswered"):
            sessions_of(dev).parse_outcome(db, step, done(pr_number=number))
        parsed = sessions_of(dev).parse_outcome(
            db,
            step,
            done(
                pr_number=number,
                answers=[
                    {"to": "t:r1:1", "disposition": "fixed", "evidence": "4e1c2a0"}
                ],
            ),
        )
    assert isinstance(parsed, ExecuteOutcome)
    assert [a.disposition for a in parsed.answers] == ["fixed"]


def test_a_done_execute_must_answer_every_input_comment(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_comment(REPO, t.pr_number, "robbie-sp", "rename this")
    dev.answer(
        dev.open_note(kind="review", task_id=t.id).id, "request_changes", "please"
    )
    dev.drive()
    step = dev.latest_step(t.id)
    (comment,) = StepInput.from_json(step.input).comments

    with (
        dev.tx() as db,
        pytest.raises(
            OutcomeInvalid, match=f"leaves comment:{comment.item_id} unanswered"
        ),
    ):
        sessions_of(dev).parse_outcome(db, step, done(pr_number=t.pr_number))


def test_a_done_execute_must_answer_every_failing_check(dev):
    t = dev.task_at_merge_gate()
    run = dev.github.add_check(REPO, t.pr_number, "lint", "failure")
    dev.sweep()
    dev.drive()
    step = dev.latest_step(t.id)
    (check,) = StepInput.from_json(step.input).checks
    ref = f"check:{check.item_id}"
    assert run

    with dev.tx() as db:
        with pytest.raises(OutcomeInvalid, match=f"leaves {ref} unanswered"):
            sessions_of(dev).parse_outcome(db, step, done(pr_number=t.pr_number))
        with pytest.raises(OutcomeInvalid, match="check:999 is not an item"):
            sessions_of(dev).parse_outcome(
                db,
                step,
                done(
                    pr_number=t.pr_number,
                    answers=[
                        {"to": ref, "disposition": "fixed", "evidence": "x"},
                        {"to": "check:999", "disposition": "fixed", "evidence": "x"},
                    ],
                ),
            )
        parsed = sessions_of(dev).parse_outcome(
            db,
            step,
            done(
                pr_number=t.pr_number,
                answers=[{"to": ref, "disposition": "fixed", "evidence": "abc"}],
            ),
        )
    assert isinstance(parsed, ExecuteOutcome)


def test_an_execute_may_not_answer_what_it_was_not_asked(dev):
    step, number = execute_after_failed_validate(dev, [finding("No test")])

    with (
        dev.tx() as db,
        pytest.raises(
            OutcomeInvalid, match="t:r9:9 is not an item of this Step's input"
        ),
    ):
        sessions_of(dev).parse_outcome(
            db,
            step,
            done(
                pr_number=number,
                answers=[
                    {"to": "t:r1:1", "disposition": "fixed", "evidence": "x"},
                    {"to": "t:r9:9", "disposition": "fixed", "evidence": "x"},
                ],
            ),
        )


def test_an_execute_that_is_not_done_need_not_answer_anything(dev):
    step, _number = execute_after_failed_validate(dev, [finding("No test")])

    with dev.tx() as db:
        parsed = sessions_of(dev).parse_outcome(
            db,
            step,
            {"status": "needs_input", "summary": "s", "question": "which?"},
        )
    assert parsed.status == "needs_input"


WORKTREE = Path("/elsewhere/worktree")
OUTCOME = Path("/tmp/outcome.json")  # noqa: S108


def test_the_skills_a_step_names_resolve_from_the_package(engine, router, tmp_path):
    """Not from the worktree: a Session works in whichever repository it is given."""
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        work = base_repo(tmp_path / "work")
        spec = DevelopmentSessions().spec(db, step, work, tmp_path / "outcome.json")

    assert spec.skills == steps.step_skills("validate")
    assert spec.skills
    for path in spec.skills:
        assert not path.is_relative_to(work)
        assert (path / "SKILL.md").is_file()


def test_a_project_design_and_a_task_design_load_different_skills(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        project_step = start_step(db, router, project_id, kind="design")
        task_step = start_step(db, router, project_id, task_id, kind="design")
        project_skills, task_skills = (
            {
                path.name
                for path in DevelopmentSessions()
                .spec(db, db.get_one(StepRow, step_id), WORKTREE, OUTCOME)
                .skills
            }
            for step_id in (project_step, task_step)
        )

    assert {"project-design", "task-design"} & project_skills == {"project-design"}
    assert {"project-design", "task-design"} & task_skills == {"task-design"}


def test_reviewing_designing_and_planning_steps_name_the_subagent_extension():
    for kind in ("validate", "review", "design", "plan"):
        assert steps.step_extensions(kind) == [steps.EXTENSIONS_DIR / "pi-subagents"], (
            kind
        )
    for kind in ("execute", "manage", "spike"):
        assert steps.step_extensions(kind) == [], kind


@pytest.mark.parametrize("kind", ["design", "plan"])
@pytest.mark.parametrize("of_a_task", [False, True])
def test_a_designing_or_planning_step_is_given_the_scout(
    engine, router, kind, of_a_task
):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        task_id = None
        if of_a_task:
            (task_id,) = add_tasks(db, router, project_id, "One")
            with writing_as(db, "development"):
                db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind=kind)
        )
        spec = DevelopmentSessions().spec(db, step, WORKTREE, OUTCOME)

    assert spec.env["PI_SUBAGENT_EXTRA_AGENT_DIRS"] == str(steps.SCOUTS_DIR)
    assert spec.exclude_tools == ["subagents_enable"]
    assert "scouting" in [path.name for path in spec.skills]
    # The lens check belongs to reviewing Steps only.
    assert spec.setup == ["platform/setup"]


def test_a_validate_session_starts_with_the_subagent_tool_itself(
    engine, router, tmp_path
):
    """Not behind pi-subagents' loader, which a Session never calls.

    Excluding `subagents_enable` makes pi-subagents expose `subagent` at once.
    """
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        work = base_repo(tmp_path / "work")
        spec = DevelopmentSessions().spec(db, step, work, tmp_path / "outcome.json")

    assert spec.exclude_tools == ["subagents_enable"]


def test_every_step_naming_the_subagent_extension_excludes_its_loader():
    for kind in ("validate", "review", "design", "plan"):
        assert steps.step_excluded_tools(kind) == ["subagents_enable"], kind
    for kind in ("execute", "manage"):
        assert steps.step_excluded_tools(kind) == [], kind


def test_a_step_without_the_subagent_extension_excludes_no_tool(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="execute")
        )
        spec = DevelopmentSessions().spec(db, step, WORKTREE, OUTCOME)

    assert spec.exclude_tools == []


def test_a_step_runs_on_the_model_its_kind_names(engine, router, tmp_path):
    config = DevelopmentConfig(models={"validate": "strong/model"})
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        validate = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        execute = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="execute")
        )
        sessions = DevelopmentSessions(config)
        work = base_repo(tmp_path / "work")
        validate_spec = sessions.spec(db, validate, work, tmp_path / "outcome.json")
        execute_spec = sessions.spec(db, execute, WORKTREE, OUTCOME)

    assert validate_spec.model == "strong/model"
    assert validate_spec.extensions == [steps.EXTENSIONS_DIR / "pi-subagents"]
    # An unnamed kind falls to Core's own `pi_model`, and names no extension.
    assert execute_spec.model is None
    assert execute_spec.extensions == []
    # Only a reviewing Step is given the lens agents and the check of them.
    assert execute_spec.setup == ["platform/setup"]
    assert "PI_SUBAGENT_EXTRA_AGENT_DIRS" not in execute_spec.env


def test_managing_designing_and_planning_steps_run_on_opus_by_default():
    opus = "anthropic/claude-opus-5-6"

    assert DevelopmentConfig().models == {"manage": opus, "design": opus, "plan": opus}


def test_a_step_runs_the_setup_its_projects_repo_names(engine, router):
    config = DevelopmentConfig(
        repos=["robbie-sp/robot", "robbie-sp/other"],
        setup={"robbie-sp/robot": ["platform/setup"]},
    )
    with transaction(engine) as db:
        named = create_project(db, router, slug="named", repo="robbie-sp/robot")
        unnamed = create_project(db, router, slug="unnamed", repo="robbie-sp/other")
        sessions = DevelopmentSessions(config)
        named_spec = sessions.spec(
            db, db.get_one(StepRow, start_step(db, router, named)), WORKTREE, OUTCOME
        )
        unnamed_spec = sessions.spec(
            db, db.get_one(StepRow, start_step(db, router, unnamed)), WORKTREE, OUTCOME
        )

    assert named_spec.setup == ["platform/setup"]
    assert unnamed_spec.setup == []


def test_this_repo_is_set_up_with_its_setup_script_by_default():
    assert DevelopmentConfig().setup == {"robbie-sp/robot": ["platform/setup"]}


def test_a_validate_context_names_the_light_lenses_and_their_models(
    engine, router, tmp_path
):
    config = DevelopmentConfig(lens_models={"correctness": "mid/model"})
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        work = base_repo(tmp_path / "work")
        outcome = tmp_path / "outcome.json"
        prompt = DevelopmentSessions(config).spec(db, step, work, outcome).prompt

    assert "- mode: light" in prompt
    assert "- lenses: intent, correctness, tests, documents" in prompt
    assert "where outside input enters" in prompt
    assert "  - correctness: mid/model" in prompt


def test_a_validate_context_names_no_lens_model_when_none_is_set(
    engine, router, tmp_path
):
    """No `lens_models` means every lens runs on the Session's own model."""
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        work = base_repo(tmp_path / "work")
        outcome = tmp_path / "outcome.json"
        prompt = DevelopmentSessions().spec(db, step, work, outcome).prompt

    assert "- mode: light" in prompt
    assert "a lens subagent's model" not in prompt


def test_an_execute_context_names_no_lenses(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with writing_as(db, "development"):
            db.get_one(DevTaskRow, task_id).branch = "task/one"
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="execute")
        )
        prompt = DevelopmentSessions().spec(db, step, WORKTREE, OUTCOME).prompt

    assert "## Review\n" not in prompt


def test_step_input_round_trips_a_managers_question():
    inp = StepInput(situation="rounds", scope_task_id=4, trigger_fact_id=77)

    assert StepInput.from_json(inp.to_json()) == inp
    assert StepInput.from_json({"owner_asked": True}).situation is None


@pytest.mark.parametrize("stored", ["rounds", None])
def test_step_input_reads_a_question_stored_under_the_old_key(stored):
    inp = StepInput.from_json({"fork": stored, "scope_task_id": 4})

    assert (inp.situation, inp.scope_task_id) == (stored, 4)
