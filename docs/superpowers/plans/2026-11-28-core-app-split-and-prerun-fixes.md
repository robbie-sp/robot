# Core/app split and pre-run fixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take Development's domain out of Core (spec §5) while the log is still empty, then make the first real self-hosted run survivable.

**Architecture:** Core keeps only spec concepts (Project, Task, Step, Session, gates, Source items) and the platform-tier GitHub Tool. Development's data lives in its own tables in `core.db`, projected from the log in the same transaction. Apps plug in through a `runtime:` object named in their manifest. The split runs as eight tasks, plus the noticeboard app, that each keep every test green: first the contract, then Development's tables (written alongside Core's), then Core stops reading each Development field and drops it.

**Tech Stack:** Python 3.14, SQLAlchemy 2 + Alembic, FastAPI, Pydantic 2, pytest, ruff (ALL), pyrefly; React + Vite UI; systemd user units; pi RPC.

**Spec:** `docs/superpowers/specs/2026-11-28-core-app-split-and-prerun-fixes-design.md` (read it first). Concepts: `context/specification.md`; structure: `context/platform-architecture.md`.

## Global Constraints

- One branch, `robbie-sp/factory-plan` (PR #9). Every commit passes `platform/check`. The e2e suite (`uv run pytest platform/tests/e2e`) stays green.
- **Migrations carry no compatibility:** nothing is in production. From Task 2 on, Core has one revision (`0001_core`) and each app at most one (`0001_<app>`); a task that changes a table regenerates its revision.
- TDD: write failing tests first, record RED, then GREEN. Test file basenames are unique across `platform/tests` and `apps/development/tests`.
- Core never imports `development`. Development may import Core.
- Owner-visible behaviour stays the same: the same journey, Notes, gates and responses. The exceptions are the ones the spec lists: details rendering, the raise form built from note fields, the restart Note's new response, the banner's skip action, and sweep and Session health.
- Tooling: ruff `select = ["ALL"]`, ruff format, pyrefly 0 errors, SQLAlchemy 2 typed models, Alembic for every table.
- Fail loudly: no defensive `None` handling and no catch-and-continue unless a task says so.
- Commit as `git -c user.name="Rob Spaul" -c user.email="13321909+robbie-sp@users.noreply.github.com" commit -m "<subject>"`. Never push.

## Review Focus

1. **A `config.toml` with an unknown key, or an `[apps.x]` table for an app that isn't installed:** Core refuses to start, with an error naming the key or the app. The installer's commented config still loads. (Tasks 1, 14)
2. **A plan-change op that targets the closing Task or puts a Task after it:** rejected exactly as the cleanup Task's rules were. (Task 6)
3. **A PR that only renames a file out of `platform/`:** goes through `merge_platform_pr`. (Task 4)
4. **A restart whose pre-flight fails** (an import error or a bad migration in the pulled code): the checkout is reset to the commit before the pull, Core keeps running, and the owner gets a "Core restart failed" Info Note. (Task 14)
5. **Starting Core after restoring `core.db` from its `.pre-<rev>` copy,** so Fact ids are reused: Sessions start normally, with no `FileExistsError`. (Task 10)

---

### Task 1: The app runtime contract, app config and a fixture app

**Files:**
- Create: `platform/core/registry/runtime.py`, `platform/core/registry/apps.py`, `apps/development/development/app.py`, `platform/tests/fixture_apps/echo/manifest.yaml`, `platform/tests/fixture_echo.py`, `platform/tests/registry/test_runtime.py`
- Modify: `platform/core/registry/manifest.py`, `platform/core/config.py`, `platform/core/services.py`, `platform/core/wiring.py`, `platform/core/inbox/handlers.py` (front door), `apps/development/manifest.yaml`, Manager (`validate_max_rounds`, repos from app config), `deploy/install.sh` (config it writes), the tests that build `Config`

**Interfaces (produces):**
- `core.registry.runtime`:
  - `Detail(BaseModel)`: `label: str`, `value: str`, `url: str | None = None`.
  - `NoteField(BaseModel)`: `name: str`, `label: str`, `choices: list[str] | None = None`.
  - `class AppRuntime(Protocol)`, with:
    - `config_model: ClassVar[type[BaseModel]]`;
    - `__init__(self, config: BaseModel)`;
    - `manager(self, services: Services, manifest: Manifest) -> Subscriber`;
    - `sessions: SessionApp`;
    - `readers: Sequence[Reader]` (empty until Task 4; type it `Sequence[object]` here and tighten in Task 4);
    - `owner_note_fields(self, apps: Mapping[str, InstalledApp]) -> list[NoteField]`;
    - `check_owner_note(self, db: Session, subject: dict[str, JsonValue], apps: Mapping[str, InstalledApp]) -> None` (raises `InvalidOwnerNote`);
    - `describe_project(self, db: Session, project_id: int) -> list[Detail]`;
    - `describe_task(self, db: Session, task_id: int) -> list[Detail]`.
- `core.registry.apps`: `@dataclass(frozen=True) InstalledApp(manifest: Manifest, runtime: AppRuntime)` and `load_apps(config: Config) -> dict[str, InstalledApp]`. `load_apps` loads the manifests, imports `manifest.runtime` (`module:Class`), validates `config.apps.get(name, {})` with `Class.config_model`, and instantiates. It raises `ValueError` naming any `[apps.<name>]` key that isn't an installed app.
- `Manifest.runtime: str` replaces `manager`; `Manifest.front_door: bool = False`. `REQUIRED_TASK_TYPES` goes. Every manifest model is `extra="forbid"`.
- `Config`: `extra="forbid"`; gains `apps: dict[str, dict[str, JsonValue]] = {}`; loses `repos` and `validate_max_rounds`.
- `Services` gains `apps: dict[str, InstalledApp]` and `front_door: str`. The front door is the one app whose manifest says `front_door: true`, else the only installed app. Two marked apps, or several apps with none marked, raise `ValueError`. Development's manifest says `front_door: true` until Task 9 moves it to noticeboard.
- `development.app.Development`, with `config_model = DevelopmentConfig` (`repos: list[str] = ["robbie-sp/robot"]`, `validate_max_rounds: int = 2`, `base_branch: str = "main"`, all `extra="forbid"`). It wraps today's Manager and `DevelopmentSessions`, and `describe_*` returns `[]` for now. Owner notes use `owner_note_fields(apps) == [NoteField(name="repo", label="Repository", choices=repos)]`.
- The `echo` fixture app (`fixture_echo:EchoApp`) has one task type, `chore` with steps `[work]`, no gates, a no-op Manager subscriber, and sessions that write `prompt="echo"` and prepare a temp workdir.

- [ ] **Step 1: Write the failing tests**, in `test_runtime.py`, `test_config.py` and `test_wiring.py`:
  - `test_load_apps_validates_app_config`: `Config(apps={"development": {"repos": ["a/b"]}})` gives Development a config with `repos == ["a/b"]`.
  - `test_load_apps_rejects_unknown_app_table`: `Config(apps={"nope": {}})` raises `ValueError` matching `"nope"`.
  - `test_app_config_rejects_unknown_key`: `{"development": {"repo": []}}` raises a `ValidationError`.
  - `test_config_rejects_unknown_key`: `Config.model_validate({"pi_arg": []})` raises.
  - `test_manifest_rejects_unknown_key`: an `extra_field` in the manifest raises.
  - `test_core_runs_with_only_the_echo_app`: `build_core` with `apps_dir=platform/tests/fixture_apps` succeeds, `services.front_door == "echo"`, and `GET /api/health` returns 200.
  - `test_core_does_not_import_development`: in a subprocess, `import core.wiring` and then assert `"development" not in sys.modules`.
- [ ] **Step 2: Run them and see them fail** (`uv run pytest platform/tests/registry/test_runtime.py platform/tests/test_config.py platform/tests/test_wiring.py -q`). They fail on missing names or on the import assertion.
- [ ] **Step 3: Implement.** `build_core` builds managers through `installed.runtime.manager(services, installed.manifest)`, and `SessionRunner` gets `{name: app.runtime.sessions}`. The Inbox's owner Notes go to `services.front_door` (drop `FRONT_DOOR_APP`). `install.sh` stops writing `repos` and `validate_max_rounds` (Task 13 rewrites it).
- [ ] **Step 4: Run `platform/check`**; everything passes, e2e included.
- [ ] **Step 5: Commit** `refactor: apps plug in through a manifest runtime; app config; Core no longer imports development`.

### Task 2: Migration reset, Development's own tables, and Development reading them

**Files:**
- Delete: `platform/migrations/versions/0001_history.py` … `0006_registry.py`
- Create: `platform/migrations/versions/0001_core.py`, `apps/development/migrations/versions/0001_development.py`, `apps/development/development/models.py` (tables), `apps/development/development/projectors.py`, `apps/development/tests/test_dev_projection.py`
- Modify: `platform/core/db.py`, `platform/migrations/env.py`, `platform/core/__main__.py` (subcommands), `platform/check`, Development's Manager, `steps.py` and `context.py` (read `DevProjectRow`/`DevTaskRow`), `pyproject.toml` (ruff per-file ignores for `apps/*/migrations/**`)

**Interfaces:**
- Consumes: Task 1's `load_apps`.
- Produces:
  - `core.db.alembic_config(db_url: str, apps_dir: Path) -> AlembicConfig`. Its `version_locations` are Core's directory plus every existing `apps/*/migrations/versions`, and it passes `apps_dir` to `env.py` as a main option. `env.py` imports each app's runtime module, so app models register on `Base.metadata`.
  - `migrate(db_path: Path, apps_dir: Path) -> None` upgrades `heads`. It first copies a behind-head file to `.pre-<sorted heads joined by '+'>`, using sqlite3's `Connection.backup`.
  - `python -m core <command>`, where the commands are `serve` (the default) and `migrations-check`. `migrations-check` runs `upgrade heads` then `alembic check` on a temporary database, and `platform/check` calls it in place of the two alembic CLI lines. Tasks 13 and 14 add more commands.
  - Development's revision is `0001_development`, with `down_revision=None`, `branch_labels=("development",)` and `depends_on="0001_core"`.
  - `DevProjectRow` (`dev_projects`): `project_id` (PK, FK `projects.id`), `repo`, `base_branch`, `slug` (unique).
  - `DevTaskRow` (`dev_tasks`): `task_id` (PK, FK `tasks.id`), `branch: str | None`, `pr_number: int | None`, `pr_url: str | None`, `pr_state: Literal["open","merged","closed"] | None`, `plan_commit: str | None`, `validate_failures: int`.
  - Development's projectors run on today's Facts and write *alongside* Core's columns:
    - `ProjectCreated` → `DevProjectRow`.
    - `TaskCreated` → `DevTaskRow` with zeros and `None`s.
    - `TaskActivated.branch` → `branch`.
    - `TaskPrRecorded` → `pr_number`, `pr_url` and `pr_state="open"`.
    - `TaskPlanAccepted` → `plan_commit`.
    - A done validate `StepDone` → `validate_failures` (fail +1, pass reset).
    - `PrMergeRequested` → reset `validate_failures`.
    - `ItemArrived` of kind `pr_merged` or `pr_closed` → `pr_state`.
    - `PrMerged` → `pr_state="merged"`.
  - Development's Manager, Sessions and context read only `DevProjectRow` and `DevTaskRow` for repo, base branch, slug, branch, PR and validate failures. Nothing in Development reads those fields from Core rows any more.

- [ ] **Step 1: Write the failing tests:**
  - `test_dev_projection.py::test_project_and_task_rows_follow_the_log`: drive the Manager-support Router through create, activate, PR, validate fail, then pass, and assert the `DevTaskRow` fields after each step.
  - `test_db.py::test_migrate_upgrades_core_and_app_heads`: after `migrate`, the tables `dev_projects` and `dev_tasks` exist.
  - `test_db.py::test_migrate_copies_with_sqlite_backup_before_upgrading`: a file at an older head gets a `.pre-…` copy containing its rows.
  - `test_main.py::test_migrations_check_passes`: `python -m core migrations-check` exits 0.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.** Generate `0001_core` with autogenerate from today's models and format it with ruff. Then generate `0001_development`. Switch Development's reads over to its own tables.
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `refactor: Development's data in its own tables, projected from the log; one Core migration`.

### Task 3: Generic details in the API and the UI

**Files:**
- Modify: `platform/core/client/schemas.py`, `platform/core/client/queries.py`, `platform/core/client/app.py`, `apps/development/development/app.py` (`describe_*`), `platform/ui/src/pages/{Projects,Tasks,Task}.tsx`, `platform/ui/src/api.ts` (regenerated), UI tests and API tests
- Create: `platform/ui/src/components/Details.tsx`

**Interfaces:**
- Consumes: `AppRuntime.describe_project/describe_task` and `Detail` from Task 1.
- Produces:
  - `ProjectOut` loses `slug`, `repo` and `base_branch`, and gains `details: list[Detail]`.
  - `TaskOut` loses `branch`, `pr_number` and `pr_url`, and gains `details: list[Detail]`.
  - The details are filled by the owning app's runtime.
  - Development's details:
    - Project: `[Detail(label="Repo", value=repo)]`.
    - Task: `Detail(label="Branch", value=branch)` once there is a branch, and `Detail(label="PR", value=f"#{n}", url=pr_url)` once there is a PR.
  - `<Details details={...} />` renders a detail with a `url` as an external link, and any other detail as a tag. The pages use it where they showed repo, branch and PR.

- [ ] **Step 1: Write the failing tests:**
  - `test_api.py::test_task_details_carry_the_pr_link`: after the fake flow records a PR, `GET /api/tasks/{id}` has `details` containing `{"label": "PR", "value": "#1", "url": …}`, and the response has no `pr_url` key.
  - A vitest `Details.test.tsx`: a detail with a url renders an `<a href>`, and one without renders a tag.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement and regenerate `api.ts`.** The UI check fails if it is stale.
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `refactor: the client shows each app's details instead of Development's fields`.

### Task 4: GitHub as a platform Tool; Sources readers belong to apps

**Files:**
- Modify:
  - `platform/core/tools/github/{facts,register,gh_cli,tool}.py`
  - `platform/core/work/{handlers,register}.py` (abandoning no longer closes PRs; `TaskCompleteRequested`/`TaskCompleted` lose `pr_number` and `touched_core`)
  - `platform/core/work/tasks/{facts,models,projectors}.py` (drop `pr_number`, `pr_url` and `TaskPrRecorded`)
  - `platform/core/work/sessions/runner.py` (drop `_record_pr`)
  - `platform/core/sources/{sweep,register,schedule,facts,models}.py`
  - `platform/core/sources/readers/` (keep only the generic `RawItem`, `ItemBatch` and `Reader`)
  - `platform/core/policy/scope.py`
  - Development: Manager `github.py`, `manager.py`, `tasks.py`; `steps.py` (`parse_outcome` checks the PR); `outcomes.py`
  - `platform/tests/fakes/github_state.py` (rename support)
  - `0001_core`, `0001_development`
- Create: `apps/development/development/github_reader.py`

**Interfaces:**
- Consumes: Task 2's `DevTaskRow` (`pr_state` included).
- Produces:
  - `PrMergeRequested(repo, pr_number, summary, findings, touches_platform: bool = False, touches_core: bool = False)`:
    - The validator *sets* both `touches_*` flags from `pr_files`, overwriting whatever the requester sent. It does no Task/PR matching.
    - The gate is `merge_platform_pr` if `touches_platform`, else `merge_pr`.
  - The handler appends `PrMerged(repo, pr_number, touched_core)` or `PrMergeFailed(repo, pr_number, error)`, taking its context from the Request row.
  - `PrCloseRequested(repo, pr_number)` is an ungated Tool call. Its handler appends `PrClosed(repo, pr_number)` or `PrCloseFailed(repo, pr_number, error)` and never raises.
  - `pr_files` returns `filename` plus `previous_filename` when present.
  - `TaskCompleteRequested(task_id)` → `TaskCompleted(task_id)`. Core's abandon handlers make no GitHub calls.
  - `core.sources`:
    - `ItemBatch(app: str, project_id: int | None, task_id: int | None, items: list[RawItem])`.
    - `class Reader(Protocol)`: `channel: str`; `due(self, db: Session) -> bool`; `read(self, db: Session, services: Services) -> list[ItemBatch]`.
    - `SweepSchedule` ticks when any installed app's reader is `due`.
    - The `SweepRequested` validator calls every reader. A reader that raises is logged, and the others still run.
    - `ItemArrived.kind` and `ItemRow.kind` are `str`; `project_id` and `task_id` are `int | None`.
  - Development:
    - `GitHubReader` (`channel="github"`): `due` is true when any open Task has `pr_state == "open"`. It reads those PRs with `read_pr`, which moves here from Core.
    - Manager, on `PrMerged`: submit `TaskCompleteRequested`, raise the "Merged" Info Note, and raise the restart Note if `touched_core`.
    - Manager, on every `TaskAbandoned` of a Task whose `pr_state == "open"`: submit `PrCloseRequested`.
    - Manager, on `PrCloseFailed`: raise the Info Note `"Closing PR #<n> failed"` with the error.
    - `Manager._abandon` loses its savepoint and its `GitHubError` handling.
    - `parse_outcome` for execute checks that the reported PR is open on the Task's branch (`OutcomeInvalid` otherwise) and sets `ExecuteOutcome.pr_url`. Development's projector records the PR from the execute `StepDone`.

- [ ] **Step 1: Write the failing tests:**
  - `test_merge_check.py::test_validator_sets_touches_from_files`: a Request with `touches_platform=False` for a PR whose files include `platform/x.py` is routed with `touches_platform=True` and held at `merge_platform_pr`.
  - `test_merge_check.py::test_rename_out_of_platform_is_platform` (Review Focus 3): the fake PR renames `platform/a.py` to `docs/a.py`, and the Request is held at `merge_platform_pr`.
  - `test_merge_handler.py::test_close_failure_is_a_fact`: a `pr_close` that raises gives `PrCloseFailed` and no exception.
  - `test_sweep.py::test_failing_reader_does_not_stop_others`: two readers, one raises, and the other's items arrive.
  - `test_mgr_github.py::test_abandoning_a_task_with_open_pr_closes_it`: `TaskAbandoned` leads to `PrCloseRequested` for the Task's PR.
  - `test_mgr_github.py::test_close_failure_raises_info_note`.
  - `test_outcomes.py::test_execute_outcome_pr_must_be_open_on_branch`.
  - The e2e paths `test_pr_closed_on_github` and the platform gate still pass unchanged.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.** Drop Development's "Abandoning failed" path, which can no longer happen.
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `refactor: GitHub is a platform Tool; PR data and the GitHub reader belong to Development`.

### Task 5: Steps and Sessions without Development's model

**Files:**
- Modify:
  - `platform/core/work/steps/{facts,projectors}.py`
  - `platform/core/work/tasks/{facts,models,projectors}.py` (drop `branch`, `validate_failures`, `TaskPlanAccept*`; `TaskActivated(task_id)`)
  - `platform/core/work/handlers.py`
  - `platform/core/work/sessions/{app,runner}.py`
  - `platform/core/registry/manifest.py`
  - `platform/core/policy/scope.py`
  - Development: `manifest.yaml`, Manager (`tasks.py`, `gates.py`, `notes.py`), `steps.py` (`prepare_workdir`), `outcomes.py`, `projectors.py` (branch at `TaskActivated`; `plan_commit` at `StepAccepted`), prompts (env var names)
  - `platform/tests/fakes/fake_pi.py`
  - the migrations

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces:
  - `StepKind` goes. `kind: str` everywhere. Manifest `project_steps: list[str]`, `TaskTypeSpec.steps: list[str]`, and `TaskTypeSpec.gates: dict[str, str] = {}`. Every gate named there must appear in `gates` (manifest validation).
  - A `StepStartRequested` validator rejects (`StepKindInvalid`, a `ValueError`):
    - a kind not in the Project's app's `project_steps`, for a Project Step;
    - a kind not in the Task type's `steps`, for a Task Step.
  - `StepAcceptRequested(step_id: int, summary: str, gate_name: str | None = None)`:
    - The validator sets `gate_name` from `task_types[task.task_type].gates[step.kind]`. A missing entry raises `StepKindInvalid`.
    - `gate()` returns `gate_name`.
    - The handler appends `StepAccepted(step_id)`.
  - The Step projector stores `result` and never interprets it.
  - `SessionApp.prepare_workdir(self, services: Services, step_id: int) -> Path` runs on a worker thread outside any transaction and raises `WorkdirFailed(Exception)` (in `core.work.sessions.app`) on failure. The runner turns `WorkdirFailed` into `StepFailed`, as R19 did.
  - `BaseOutcome` loses `pr_number`; `ExecuteOutcome` gains `pr_number` and `pr_url`.
  - The runner sets `ROBOT_OUTCOME_PATH`, `ROBOT_STEP_ID`, `ROBOT_STEP_KIND`, `ROBOT_TASK_ID` and `ROBOT_SESSION_ID`. No `DEV_` remains.
  - Development's manifest says `build.gates: {plan: accept_task_plan}`. Its Manager submits `StepAcceptRequested` and reacts to `StepAccepted`. The Task-plan Review Note reads `section_md` and `commit_sha` from the Step's result.
  - Development's branch is `dev/<slug>/<position>-<slugify(title) or task-<id>>`, set by its projector on `TaskActivated`.

- [ ] **Step 1: Write the failing tests:**
  - `test_steps.py::test_step_kind_must_be_declared`: echo's `chore` Task with kind `"plan"` raises `StepKindInvalid`, and with `"work"` it is accepted.
  - `test_steps.py::test_step_accept_gate_comes_from_manifest`: the requester sends `gate_name="nope"` and the Request is held at `accept_task_plan`.
  - `test_runner.py::test_workdir_failure_fails_the_step`.
  - `test_runner.py::test_env_names_are_robot`: the spec env contains `ROBOT_OUTCOME_PATH` and no key starting with `DEV_`.
  - `test_dev_projection.py::test_branch_set_on_activation`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `refactor: Step kinds and acceptance gates come from the manifest; Sessions carry no Development fields`.

### Task 6: Projects and the closing Task

**Files:**
- Modify:
  - `platform/core/work/projects/{facts,models}.py`
  - `platform/core/work/handlers.py`
  - `platform/core/work/plan_change.py`
  - `platform/core/work/tasks/{facts,models,projectors}.py`
  - `platform/core/work/register.py`
  - `platform/core/policy/scope.py`
  - Development: Manager (`projects.py`), `outcomes.py` (its own plan-change model, without `task_type`), `projectors.py`, `context.py`
  - the migrations
- Move: `platform/core/work/slug.py` → `apps/development/development/slug.py`, with its tests

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces:
  - `ProjectCreateRequested(title, goal, subject: dict[str, JsonValue], owner_note_id: int | None)` → `ProjectCreated(project_id, title, goal, subject)`. `ProjectRow` drops `slug`, `repo` and `base_branch`. Core creates no Tasks.
  - Development's projector parses `subject` as `DevProjectSubject(repo, base_branch, slug)` (`extra="forbid"`). An invalid subject raises, so the Request rolls back.
  - `TaskCreateRequested(project_id: int, task_type: str, title: str, description: str, closing: bool = False)` → `TaskCreated(project_id, task_type, title, description, position, closing)`:
    - The validator rejects a `task_type` the app doesn't declare, and a second closing Task in the same Project.
    - Position: a closing Task goes last; any other Task goes just before the closing Task, or last if there is none.
  - `TaskRow.closing: bool`. `task_type` is a free `str`.
  - `CreateOp` gains `task_type: str`. In `plan_change_errors`, every cleanup rule becomes a closing rule, with messages `"task N is the closing task"` and `"nothing may come after the closing task"`.
  - Development's Manager, on an owner Note naming a repo, submits `ProjectCreateRequested` (subject: repo, base branch from app config, a unique slug from `dev_projects`), then `TaskCreateRequested(task_type="cleanup", closing=True, …)` with today's title and description, then the plan Step. Its outcome's ops are converted to Core ops with `task_type="build"`.

- [ ] **Step 1: Write the failing tests:**
  - `test_projects.py::test_project_created_holds_only_core_fields`.
  - `test_tasks.py::test_closing_task_stays_last`.
  - `test_tasks.py::test_second_closing_task_rejected`.
  - `test_tasks.py::test_undeclared_task_type_rejected`.
  - `test_plan_change.py::test_op_on_closing_task_rejected` and `::test_nothing_after_closing_task` (Review Focus 2).
  - `test_mgr_projects.py::test_owner_note_creates_project_cleanup_task_then_plan` (the order of the three Requests).
  - `test_dev_projection.py::test_invalid_subject_rolls_back`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `refactor: Projects are domain-free; the cleanup Task is Development's closing Task`.

### Task 7: Tasks without a Project; blocked on an app

**Files:**
- Modify:
  - `platform/core/work/{steps,tasks,projects,sessions}/*`
  - `platform/core/work/handlers.py`
  - `platform/core/work/sessions/runner.py`
  - `platform/core/sources/models.py`
  - the migrations
  - `platform/tests/fixture_echo.py` (it can create a Task)

**Interfaces:**
- Produces:
  - `TaskCreateRequested.project_id: int | None`, with `position` `None` when there is no Project. `TaskRow.project_id` and `TaskRow.position` are nullable.
  - `StepStartRequested(kind, project_id: int | None, task_id: int | None, input)` requires at least one of the two ids.
  - `StepCreated` and `StepRow` gain `app: str`, taken from the Task or the Project.
  - `touch_activity` is skipped when there is no Project.
  - `blocked_on: Literal["owner", "app", "world"]`.
  - Runner rule: at most one active Step per Project, or per Task when the Task has no Project. Sessions take their app from `StepRow.app`.

- [ ] **Step 1: Write the failing test** `test_runner.py::test_projectless_task_runs_a_step`. Using the echo app and the fake pi: create a Task with no Project, start a `work` Step, run the runner, and assert the Step ends `done` with a `SessionEnded`. Also write `test_tasks.py::test_block_on_app`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `feat: Tasks without a Project can run Steps; Tasks can block on an app`.

### Task 8: Owner Notes through the app; Note responses carry Requests; Core proven domain-free

**Files:**
- Modify:
  - `platform/core/inbox/{notes,handlers,register}.py`
  - `platform/core/client/{app,schemas,queries}.py`
  - `platform/ui/src/components/RaiseNote.tsx`, `platform/ui/src/api.ts`
  - Development: Manager (`projects.py`, `notes.py`, `manager.py`), `app.py`
- Create: `platform/tests/test_core_is_domain_free.py`

**Interfaces:**
- Produces:
  - `NoteRaiseRequested` drops `target_repo` and gains `subject: dict[str, JsonValue] = {}`. An owner Note with a `target_project_id` goes to that Project's app. Any other goes to the front-door app, and the Inbox first calls `services.apps[front_door].runtime.check_owner_note(db, subject, services.apps)`. `InvalidOwnerNote` gives 400 and nothing is logged.
  - `NoteResponse.request: NoteRequest | None = None`, where `NoteRequest(type: str, payload: dict[str, JsonValue])`. Answering with such a response submits `FACT_TYPES[type].model_validate(payload)` as `owner`, in the same transaction and with scope checked. The client's `restart_now` special case goes, and Development's restart Note carries `CoreRestartRequested` on "Restart now".
  - `GET /api/apps` returns `list[AppOut(name: str, note_fields: list[NoteField], front_door: bool)]`. It replaces `GET /api/config`.
  - `RaiseNoteIn(text: str, project_id: int | None = None, subject: dict[str, JsonValue] = {})`.
  - The UI's raise form renders the front-door app's `note_fields`, with a choice field as a `<select>`.
  - `Router.assert_complete` checks both ways: every `SCOPE` type has a handler, and every registered type has a `SCOPE` entry (`test_router.py::test_assert_complete_both_directions`). `build_core` calls it.
  - `test_core_is_domain_free.py`:
    - Scans `platform/core/**/*.py`, excluding `core/tools/github/`, for `\b(slug|branch|base_branch|cleanup|verdict|validate_failures|pr_number|pr_url|repos|development|noticeboard)\b|DEV_`.
    - Scans `platform/ui/src/**/*.{ts,tsx}` for `\b(pr_url|pr_number|branch|repo)\b`.
    - Both must find nothing. A failure lists the file, line and match.

- [ ] **Step 1: Write the failing tests:**
  - `test_inbox.py::test_owner_note_for_unconfigured_repo_rejected`: subject `{"repo": "x/y"}` gives 400, and the Fact count is unchanged.
  - `test_inbox.py::test_response_request_submitted_as_owner`: answering a Note whose response carries `CoreRestartRequested` logs that Request with principal `owner`.
  - `test_api.py::test_apps_lists_note_fields`.
  - `test_core_is_domain_free.py`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.** Rename any remaining generic uses of the words the scan forbids.
- [ ] **Step 4: Run `platform/check`, then the e2e suite 3 times.**
- [ ] **Step 5: Commit** `refactor: owner Notes go through the front-door app; Note responses carry Requests; Core holds no Development terms`.

### Task 9: The noticeboard app

**Files:**
- Create: `apps/noticeboard/{pyproject.toml,manifest.yaml}`, `apps/noticeboard/noticeboard/{__init__.py,app.py,manager.py}`, `apps/noticeboard/tests/test_noticeboard.py`
- Modify:
  - `pyproject.toml`: workspace member, `testpaths`, `pythonpath`, ruff `src`, pyrefly
  - `platform/core/inbox/{notes,handlers,models,register}.py` (forwarding)
  - `platform/core/policy/scope.py`
  - `apps/development/manifest.yaml` (drop `front_door`)
  - Development's Manager: start a Project on `NoteForwarded` to it; drop its `CoreRestartFailed` reaction
  - the e2e harness and tests where they assume Development receives owner Notes directly

**Interfaces:**
- Consumes: Task 8's owner-Note routing and `check_owner_note(db, subject, apps)`.
- Produces:
  - `NoteForwardRequested(note_id: int, to_app: str)`, scope `manager:*`. The handler raises `NoteNotForwardable(ValueError)` unless:
    - the Note is open and raised by `owner`;
    - the Note's current app is the requester's `ctx.app`;
    - `to_app` is an installed app.

    Otherwise it appends `NoteForwarded(note_id, from_app, to_app)`, and the projector sets `NoteRow.app = to_app`.
  - Noticeboard:
    - Manifest: `name: noticeboard`, `front_door: true`, `runtime: noticeboard.app:Noticeboard`, empty `task_types`, `project_steps`, `gates` and `policy_defaults`.
    - `NoticeboardConfig(route_to: str = "development")`, `extra="forbid"`.
    - `owner_note_fields(apps)` and `check_owner_note(db, subject, apps)` delegate to `apps[route_to].runtime`.
    - Manager `manager:noticeboard`:
      - on `NoteRaised` by `owner` with `app == "noticeboard"`, it submits `NoteForwardRequested(note_id, route_to)`;
      - on `CoreRestartFailed`, it raises the Info Note `"Core restart failed"` with the error. This moves from Development unchanged.
  - Development's Manager reacts to `NoteForwarded` with `to_app == "development"` exactly as it reacted to a new-Project `NoteRaised`.

- [ ] **Step 1: Write the failing tests:**
  - `test_noticeboard.py::test_owner_note_is_forwarded_to_route_to`: a Note raised to noticeboard gives `NoteForwarded(to_app="development")`, and `NoteRow.app == "development"`.
  - `test_noticeboard.py::test_core_restart_failed_raises_info_note`.
  - `test_inbox.py::test_forward_rejected_unless_current_app`: `manager:development` forwarding a Note that belongs to noticeboard raises `NoteNotForwardable`.
  - `test_inbox.py::test_project_note_goes_to_project_app`: a Note with `target_project_id` has `app == "development"` with no forward.
  - The e2e full journey passes through noticeboard: the Note's Facts include `NoteForwarded` before `ProjectCreated`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`, then the e2e suite 3 times.**
- [ ] **Step 5: Commit** `feat: the noticeboard app is the front door and forwards owner Notes`.

### Task 10: Session profile and spawn safety

**Files:**
- Modify: `platform/core/config.py`, `platform/core/work/sessions/harness/pi.py`, `platform/core/work/sessions/{facts,models,runner}.py`, `platform/core/client/session_log.py` / `app.py` (find the log by run id), migrations
- Test: `platform/tests/sessions/test_harness.py`, `test_runner.py`

**Interfaces:**
- Produces:
  - `Config.pi_args` defaults to `["--no-extensions", "--no-skills", "--no-prompt-templates"]`. `Config.pi_model: str | None = None` is passed as `--model <pi_model>` when set.
  - `run_pi` catches `OSError` from spawning and returns `HarnessResult(error="could not start pi: …")`.
  - `SessionStarted(step_id, run_id: str)`, where `run_id` is `uuid4().hex`. `SessionRow.run_id` holds it. Artifacts go to `artifacts/sessions/<run_id>/`.

- [ ] **Step 1: Write the failing tests:**
  - `test_harness.py::test_command_line_has_profile_flags_and_model`.
  - `test_harness.py::test_missing_pi_is_an_error_result`: `pi_command=["/nonexistent"]` gives an error result and no exception.
  - `test_runner.py::test_reused_session_id_starts` (Review Focus 5): pre-create `artifacts/sessions/<the next Fact id>/`, start a Step, and it runs.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `fix: Sessions run without the owner's pi extensions; spawn failures fail the Step; artifacts keyed by run id`.

### Task 11: Timeouts on every `gh` and `git` call

**Files:**
- Modify: `platform/core/tools/github/gh_cli.py`, `platform/core/config.py`, `platform/core/wiring.py`, `platform/tests/fakes/bin/*` (a hang switch)
- Test: `platform/tests/tools/test_gh_cli.py`

**Interfaces:**
- Produces:
  - `Config.gh_timeout_s: int = 120` and `Config.git_timeout_s: int = 600`.
  - `GhCli(..., gh_timeout_s: int, git_timeout_s: int)`: `gh` commands use the first, and clone/fetch/worktree commands the second.
  - `subprocess.TimeoutExpired` → `GitHubError("… timed out after Ns")`.
  - Every call's env is `os.environ | {"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"}`.

- [ ] **Step 1: Write the failing tests:**
  - `test_gh_cli.py::test_hanging_gh_times_out`: the fake gh sleeps, with a timeout of 1 s, and `GitHubError` matches `"timed out"`.
  - `test_gh_cli.py::test_prompts_disabled`: the fake records its env, and both variables are `"0"`/`"1"`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `fix: every gh and git call has a timeout and never prompts`.

### Task 12: Skip a poisoned Fact; fuller health; logging

**Files:**
- Modify:
  - `platform/core/history/subscribers.py`
  - `platform/core/wiring.py`
  - `platform/core/client/{app,schemas}.py`
  - `platform/core/notifier/hub.py`
  - `platform/core/sources/schedule.py`
  - `platform/core/policy/scope.py`
  - `platform/core/__main__.py`
  - `platform/ui/src/App.tsx`, `platform/ui/src/lib/health.ts`, `api.ts`
- Create: `platform/core/history/skip.py` (Request, Fact and handler)

**Interfaces:**
- Produces:
  - `SubscriberRunner.stopped: dict[str, Stopped]`, where `Stopped(error: str, fact_id: int)`.
  - `SubscriberRunner(…, on_stop: Callable[[], None] | None)`.
  - `SubscriberRunner.resume(name: str) -> None` restarts that subscriber's loop. `run` keeps the TaskGroup so it can add the loop.
  - `SubscriberSkipRequested(subscriber: str, fact_id: int)`, scope `owner`:
    - The handler checks that the subscriber is stopped at `fact_id` (`ValueError` otherwise).
    - It appends `SubscriberSkipped(subscriber, fact_id, error)` and sets that cursor to `fact_id`.
    - After commit, it calls `resume`.
  - `POST /api/subscribers/{name}/skip` with body `{fact_id}`.
  - `HealthOut`:
    - `stopped: dict[str, StoppedOut(error, fact_id)]`;
    - `sweep: SweepHealthOut(last_ok_at: datetime | None, last_error: str | None, last_error_at: datetime | None)`, which `SweepSchedule` keeps in memory;
    - `sessions: list[RunningSessionOut(id, step_id, started_at)]`.
  - `Notifier.broadcast_health()` sends `{"type": "health"}`, and `on_stop` calls it through the event loop.
  - The UI banner shows each stopped subscriber with its error and a "Skip this Fact" button. It also shows "GitHub sweep failing since <time>: <error>" when `last_error_at` is more than 30 minutes after `last_ok_at` (or `last_ok_at` is `None`).
  - `core/__main__.py` calls `logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")`.

- [ ] **Step 1: Write the failing tests:**
  - `test_subscribers.py::test_skip_resumes_after_the_poisoned_fact`: a subscriber raises on Fact N, the skip is submitted, the subscriber then handles N+1, and `SubscriberSkipped` is logged.
  - `test_subscribers.py::test_skip_wrong_fact_rejected`.
  - `test_api.py::test_health_reports_sweep_and_sessions`.
  - `health.test.ts`: the sweep-failing banner rule.
  - `test_main.py::test_logging_configured`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `feat: skip a Fact a subscriber stopped on; health shows sweeps and Sessions; logging`.

### Task 13: Nightly backups

**Files:**
- Create: `platform/core/backup.py`, `deploy/robot-core-backup.service`, `deploy/robot-core-backup.timer`
- Modify: `platform/core/__main__.py` (the `backup` command), `platform/core/config.py`, `deploy/install.sh` (enable the timer)
- Test: `platform/tests/test_backup.py`, `platform/tests/test_deploy.py`

**Interfaces:**
- Produces:
  - `Config.backup_dir: ExpandedPath | None = None` (meaning `<runtime>/backups`) and `Config.backup_keep_days: int = 14`.
  - `core.backup.backup(config: Config, now: datetime) -> list[Path]` writes `core-<YYYYmmdd-HHMMSS>.db` with `sqlite3.Connection.backup` and `artifacts-<same>.tar.gz`. It deletes backups older than `backup_keep_days` and returns the new paths.
  - `python -m core backup`.
  - The timer is `OnCalendar=daily`, `Persistent=true`.

- [ ] **Step 1: Write the failing tests:**
  - `test_backup.py::test_backup_has_latest_facts_while_db_open`: with a connection open and WAL in use, the backup holds the newest Fact.
  - `test_backup.py::test_old_backups_pruned`.
  - `test_deploy.py::test_install_enables_backup_timer`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `feat: nightly local backups of core.db and artifacts`.

### Task 14: Safe restart and automatic rollback

**Files:**
- Create: `deploy/update.sh`, `deploy/rollback.sh`, `deploy/robot-core-rollback.service`, `platform/core/preflight.py`
- Modify:
  - `platform/core/client/restart.py`
  - `platform/core/client/requests.py` (`CoreRestartRequested.mode`)
  - `platform/core/work/sessions/runner.py` (draining)
  - `platform/core/wiring.py` (record last-good)
  - `platform/core/__main__.py` (`preflight`)
  - `deploy/robot-core.service`, `deploy/install.sh`
  - Development `notes.py` (the restart Note lists running Sessions and offers "Restart when idle")
- Test: `platform/tests/client/test_restart.py`, `platform/tests/test_deploy.py`, `platform/tests/test_preflight.py`

**Interfaces:**
- Produces:
  - `CoreRestartRequested(mode: Literal["now", "when_idle"] = "now")`.
  - `restart.RestartCoordinator`, held on `Services`:
    - `request(mode)`;
    - `draining: bool`;
    - when draining and no Session is running, the runner calls `coordinator.idle()`, which starts the update.
  - While draining, `SessionRunner.startable` returns `[]`.
  - The update:
    1. Record `HEAD`.
    2. Run `deploy/update.sh <checkout>`: `git pull --ff-only`, `uv sync --frozen`, `npm ci`, then build the UI into a temp dir and swap it in.
    3. Run `uv run --frozen python -m core preflight`.
    4. On any failure: `git reset --hard <recorded HEAD>` and `uv sync --frozen`, then record `CoreRestartFailed(error)`, and Core keeps running.
    5. Otherwise exit 75.
  - `core.preflight.preflight(config: Config) -> None`: load the config and apps, copy `core.db` with `Connection.backup` into a temp runtime dir, migrate the copy, and `build_core` against it without serving. It raises on any failure, and `python -m core preflight` exits 1 with the error.
  - After the server starts, Core writes `<runtime>/last-good.json` (`{"commit": <git HEAD of checkout_dir>, "heads": [<migration heads>]}`).
  - The unit gains `StartLimitIntervalSec=120`, `StartLimitBurst=5` and `OnFailure=robot-core-rollback.service`.
  - `rollback.sh`:
    1. Read `last-good.json` and `git reset --hard` the checkout to its commit.
    2. Run `uv sync --frozen`.
    3. If `core.db.pre-<heads joined by '+'>` exists and is newer than `last-good.json`, restore it.
    4. `systemctl --user reset-failed robot-core && systemctl --user start robot-core`.
  - `install.sh` calls `update.sh`. On first install it writes a fully commented `config.toml`, one commented line per setting with its default. It installs both new units.

- [ ] **Step 1: Write the failing tests:**
  - `test_restart.py::test_preflight_failure_resets_checkout` (Review Focus 4): a temp git checkout whose pulled commit breaks `python -m core preflight` (stubbed through a `PATH` shim) ends at the old `HEAD`, `CoreRestartFailed` is recorded, and nothing exits.
  - `test_restart.py::test_when_idle_waits_for_sessions`: with a running Session, no update starts; when it ends, the update starts.
  - `test_preflight.py::test_preflight_migrates_a_copy`: the real `core.db` is unchanged after preflight.
  - `test_deploy.py::test_rollback_restores_last_good`: run `rollback.sh` with stub `systemctl` and `uv` on a temp repo and runtime dir. The checkout ends at the last-good commit and the `.pre-` copy is restored.
  - `test_deploy.py::test_install_config_is_all_comments_and_loads`.
  - `test_deploy.py::test_install_and_restart_share_update_script`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `platform/check`.**
- [ ] **Step 5: Commit** `feat: restart drains Sessions, pre-flights the new code, and rolls back automatically`.

### Task 15: Architecture, spec and CLAUDE.md

**Files:** `context/platform-architecture.md`, `CLAUDE.md`. Edit `context/specification.md` only if a concept changed; none is expected.

- [ ] **Step 1: Edit the architecture doc:**
  - **§6:** Core derives a Request's gate in a pre-decision validator, from the PR's files for merges and from the manifest for Step acceptance. A requester never asserts its gate.
  - **§11:** apps plug in through the manifest's `runtime`. App tables and projectors live in `core.db`. App migrations form an Alembic branch.
  - **§14:** app State is in `core.db` for now.
  - **§24:** update the shortcuts:
    - app tables in `core.db`;
    - the UI renders app details, not Views;
    - manifest Step kinds and gates are checked but don't drive the sequence;
    - restart drains and rolls back;
    - backups are local;
    - Sessions run with a minimal pi profile on the host;
    - the front door is the fixed-code noticeboard app (also §7), until the platform app's agent Manager exists.
  - **CLAUDE.md:** replace "the Desk" with what the spec actually defines.

  No duplication: reference rather than restate.
- [ ] **Step 2: Check** with `grep -n "Desk" CLAUDE.md context/*.md`, which should find nothing unintended, then run `platform/check`.
- [ ] **Step 3: Commit** `docs: architecture reflects the Core/app split and the pre-run fixes`.

### Task 16: Clean up and update PR #9 (after the final whole-branch review)

- [ ] **Step 1:** `git rm` this plan and its design. Run `platform/check` and the e2e suite 3 times.
- [ ] **Step 2: Commit** `chore: remove the split design and plan`. Push, and update PR #9's description: what changed, the checks, and the remaining accepted risks.
