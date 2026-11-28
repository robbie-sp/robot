# Core/app split and pre-run fixes — design

Folds into PR #9 (`robbie-sp/factory-plan`) before it merges. Source of the findings: the deep review (`.superpowers/sdd/2026-11-22-development-app-v1/deep-review.md`, C1–C2, A1–A6, D1). Vocabulary: `context/specification.md`; structure: `context/platform-architecture.md`.

## Intent

v1 put Development's domain inside Core: repos, branches, PRs, the cleanup Task, Step kinds, validate verdicts, the merge gate and the GitHub sweep live in `platform/core`, and `core.wiring` imports `development`. That breaks spec §5 ("the platform holds no domain knowledge and no domain logic") and every second app would have to fight it.

**Why now:** nothing is installed, so the log is empty. Fact shapes, tables and migrations can change freely today; after the first real run every Development-shaped Core Fact is permanent history. Doing it here, with the fakes and the e2e suite as a net, is also safer than having the untested app refactor its own runtime.

Then the five fixes the deep review rated must-do before the first real self-hosted run, so that first run is survivable.

## Goals

1. **Core holds no Development knowledge.** No `repo`, `branch`, `slug`, `pr_*`, `cleanup`, `verdict`, `validate`, `build` or `DEV_` in `platform/core` (outside the platform-tier GitHub Tool and Sources' generic item fields); Core never imports `development`.
2. **The permanent record is domain-free.** Core Facts and tables carry only spec concepts. Development's data is *its* data, projected from the log into its own tables.
3. **Apps plug in through their manifest**, not through `wiring.py`.
4. **The five pre-run fixes** (below).
5. Behaviour the owner sees is unchanged: the same journey, Notes and gates; the e2e suite proves it.

## Non-goals (deferred, recorded in architecture §24)

- The manifest driving the Step sequence and failure rule (the Manager still decides "after plan comes execute"); Core only *checks* Step kinds against the manifest.
- `core.app_api` façade; apps keep importing Core modules.
- `state/<app>.db`: app tables live in `core.db` (see Approaches).
- Views (A2UI): the UI stays Core's fixed screens, made domain-free by generic "details".
- Performer and due date on Tasks; Triggers as data; the outbox executor (B2); `BEGIN IMMEDIATE`; Fact upcasting.
- Agent hardening beyond the Session profile (machine user, bwrap, API token).

## Anti-goals

- A generic workflow engine invented from one app. Only lift into Core what the spec names (Project, Task, Step, Session, gates, Sources items).
- A requester choosing its own gate where Core can derive it.
- Any loss of the e2e coverage, or a regression in the owner's journey.

## Approaches

**Where Development's data lives.**

| | What | Trade-off |
|---|---|---|
| **A. App tables in `core.db`, projected from the log (chosen)** | `apps/development` defines tables (`dev_projects`, `dev_tasks`) and registers projectors — on Core Facts (`ProjectCreated`, `TaskActivated`, `StepDone`…) and on its own subject data — that run in the same transaction as the append. Migrations in the app package as an Alembic branch. | Atomic with the log, exactly like Core's tables; no new mechanism. Departs from architecture §14's `state/<app>.db` (recorded in §24). |
| B. Opaque JSON `subject` column on Core rows | App data stored as JSON on `projects`/`tasks`. | No app migrations, but Core rows hold app data, app projectors write Core tables, and queries over JSON. |
| C. `state/development.db` | Spec's layout, kept by an app subscriber with its own cursor. | Two databases: projections lag the log and can't commit with it; the Manager reads two stores inconsistently. Too much for now. |

**How app data enters.** Generic Core Requests carry an opaque, app-validated `subject: dict[str, JsonValue]` where an app needs data at creation (Project: repo, base branch, slug). Everything else Development needs is derived by its projectors from Core Facts and Step results (branch at activation, PR from the execute outcome, validate failures from verdicts). Development ends up with **no Request types of its own** in v1.

**Merging stays a Core Tool call**, with the gate derived by Core from the PR's files (keeps Invariant 2 enforced by Core). The check that the PR matches the Task moves out of Core (it's Development data); the owner still approves every merge.

## Design

### Core work model (domain-free)

Migrations are **rewritten from scratch** and regenerated freely by any task (nothing is in production, so no compatibility is kept): Core's chain is squashed into new revisions; Development's tables get their own Alembic branch in `apps/development/migrations/`, depending on Core's head. `migrate` upgrades `heads` and `alembic check` covers both.

| Concept | Core keeps | Removed from Core |
|---|---|---|
| **Project** | id, app, title, goal, state, last_activity_at, consecutive_failures; `ProjectCreateRequested/ProjectCreated(title, goal, subject, owner_note_id)` | repo, base_branch, slug; the automatic cleanup Task |
| **Task** | id, app, project_id (**nullable**), task_type (str, must be one of the app manifest's `task_types`), position (nullable; within a Project), `closing` (bool: stays last, untouched by plan ops), title, description, state, blocked_on (`owner\|app\|world`), blocked_reason, consecutive_failures | branch, pr_number, pr_url, validate_failures, `TaskPrRecorded`, `TaskPlanAccepted`; `TaskActivated.branch`; `TaskCompleteRequested/TaskCompleted.pr_number/touched_core` |
| **Step** | kind: str, checked against the manifest (`project_steps` for Project Steps; the Task type's `steps` for Task Steps); result stored, never interpreted | `StepKind` literal; the verdict parsing in the Step projector |
| **Requests** | `TaskCreateRequested` (generic, used for the cleanup Task; `closing` allowed), `ProjectPlanChangeRequested` (ops; create ops carry `task_type`; the `closing` Task replaces "cleanup" in the rules), Task block/unblock/abandon/complete, Project abandon/complete, `StepStartRequested` | Core abandon no longer closes PRs |
| **Step acceptance** | **`StepAcceptRequested(step_id, summary)` → `StepAccepted(step_id)`**. The gate is derived by Core from the manifest: `task_types.<type>.gates.<step kind>` (Development: `build.gates.plan: accept_task_plan`). Replaces `TaskPlanAcceptRequested`. | — |

`project_busy`/completion rules stay in the Manager.

**Tasks without a Project (builder-check call):** the record allows them now so it never has to change shape; no app creates one yet. Step and Session Facts and rows carry `app` and an optional `project_id` (Steps take the app from their Task or Project); `ItemArrived`/items take an optional `project_id`; `touch_activity` is skipped when there is no Project. The runner's rule becomes "at most one active Step per Project, or per Task when it has no Project". Core-level tests cover a Project-less Task running a Step; the UI and the Manager don't handle them yet (recorded in §24).

### The app contract in code

Manifest: `manager:` becomes **`runtime: development.app:Development`**; a new `front_door: bool` marks the one app that receives owner Notes not about a Project (if none is marked and only one app is installed, that app); task types gain optional `gates: {<step kind>: <gate>}`; Core's `REQUIRED_TASK_TYPES` goes. Core validates that every gate named in `task_types.*.gates` is in `gates`.

The runtime object (a Protocol in `core.registry`) is everything Core calls of an app:

| Member | Used by |
|---|---|
| `manager(services) -> Subscriber` | wiring (replaces importing `manifest.manager`) |
| `sessions: SessionApp` — `prepare_workdir(services, step_id) -> Path` (runs outside a transaction), `spec(...)`, `parse_outcome(...)` | Session runner (it no longer calls the GitHub Tool or records PRs) |
| `readers: list[Reader]` | Sources sweep |
| `config_model: type[BaseModel]` | Core validates `[apps.<name>]` from `config.toml` with it (`extra="forbid"`) |
| `owner_note_fields(apps) -> list[NoteField]` and `check_owner_note(db, subject, apps)` | Client (raise form) and Inbox (rejects an invalid subject at submission); `apps` lets a front-door app delegate to the app it forwards to |
| `describe_project(db, id)` / `describe_task(db, id) -> list[Detail(label, value, url?)]` | Client: `ProjectOut.details`, `TaskOut.details` |

Importing the runtime module imports the app's models and projectors. Alembic's `env.py` loads the runtimes from `apps_dir` so autogenerate and `check` see app tables.

**Policy scope** stays Core's table for Core Request types; `Router.assert_complete` checks both directions (B5).

### What moves into `apps/development`

- **Tables:** `dev_projects(project_id, repo, base_branch, slug)`, `dev_tasks(task_id, branch, pr_number, pr_url, plan_commit, validate_failures)`.
- **Projectors:** on `ProjectCreated` (parse `subject` with the app's model; reject on invalid), `TaskActivated` (branch `dev/<slug>/<position>-<slug(title) or task-<id>>`), `StepDone` (execute outcome's `pr_number/pr_url`; validate verdict counter), `StepAccepted` (plan commit), `PrMergeRequested` (reset validate counter).
- **Outcome checks:** `parse_outcome` checks a reported PR is open on the Task's branch and fills `pr_url` (what `_record_pr` did). Outcome env vars become `ROBOT_OUTCOME_PATH`, `ROBOT_STEP_ID`, `ROBOT_STEP_KIND`, `ROBOT_TASK_ID`, `ROBOT_SESSION_ID`; prompts updated.
- **Manager:** on `ProjectCreated` submits the closing cleanup Task (`TaskCreateRequested`, `closing=True`) before the first plan Step; on `TaskAbandoned` with an open PR submits `PrCloseRequested`; on `PrMerged` submits `TaskCompleteRequested` and, if `touched_core`, raises the restart Note; plan-change outcomes are converted to Core ops with `task_type="build"`; reads PR/branch data from `dev_tasks`. The `_abandon` savepoint goes (B1 disappears: abandoning no longer calls GitHub).
- **GitHub reader** (Sources): lists open PRs from `dev_tasks`, reads them through Core's GitHub Tool, returns raw items with `project_id/task_id`. Core assigns trust and records `ItemArrived` (`kind: str` now).
- **Config:** `[apps.development]` holds `repos`, `validate_max_rounds`. Core keeps Tool and runtime settings (`core_repo`, `merge_method`, git identity, `gh_bin`…).

### The noticeboard app (the front door)

Owner's decision: the front door is an app of its own, `apps/noticeboard`, not Development and not a Core setting.

- Manifest: `name: noticeboard`, `front_door: true`, runtime `noticeboard.app:Noticeboard`, no task types, gates or Projects. Config `[apps.noticeboard] route_to: str = "development"`.
- Its Manager (fixed code in v1; an agent Session later) reacts to each owner Note raised to it by submitting **`NoteForwardRequested(note_id, to_app)`**, a Core Inbox Request (scope: Managers; only the Note's current app may forward it, only an open owner Note). The handler appends `NoteForwarded(note_id, from_app, to_app)`, and the Note's app becomes `to_app`. Development starts a Project on `NoteForwarded` to it, as it did on `NoteRaised`.
- `owner_note_fields` and `check_owner_note` delegate to the `route_to` app, so the raise form and its validation are Development's.
- It owns the "Core restart failed" Info Note (reacting to `CoreRestartFailed`), which is platform business, not Development's.
- Architecture §7/§24: the front door is the fixed-code noticeboard app until the platform app's agent Manager exists.

### GitHub as a platform-tier Tool (stays in Core)

- `PrMergeRequested(repo, pr_number, summary, findings)`: a validator reads the PR's files (paginated, **including `previous_filename`**) and sets `touches_platform`/`touches_core` itself (no mismatch rejection, so no race: B7). Gate: `merge_platform_pr` (pinned) if platform, else `merge_pr`; the requesting app must declare both. Handler appends `PrMerged(repo, pr_number, touched_core)` or `PrMergeFailed`. Task context comes from the Request's `FactContext`.
- `PrCloseRequested(repo, pr_number)`: ungated Tool call; appends `PrClosed` or `PrCloseFailed` (never raises).

### Inbox, client and UI

- Owner Note: `NoteRaiseRequested` loses `target_repo`; gains `subject: dict[str, JsonValue]` (validated by the front-door app's `check_owner_note`). An owner Note about a Project goes to that Project's app; any other goes to the front-door app.
- **Note responses may carry the owner Request they submit:** `NoteResponse.request: {type, payload} | None`; answering submits it as the owner inside the answer transaction (scope still checked as owner). The client's `restart_now` special case goes.
- API: `GET /api/apps` → each app with its `note_fields` (label, name, choices) — replaces `ConfigOut.repos`; `ProjectOut/TaskOut` lose repo/branch/PR fields and gain `details`. The UI renders details generically (PR link included) and builds the raise form from `note_fields`. `api.ts` regenerated.

### The five pre-run fixes

1. **Session profile and spawn safety.** Default `pi_args` = `--no-extensions --no-skills --no-prompt-templates` (context files stay on); new `pi_model` config passed as `--model` when set. `run_pi` catches `OSError` from spawning and returns an error result (Step fails, no crash). Session artifact dirs are keyed by a uuid stored in `SessionStarted` (never by Fact id). `Config` and `Manifest` models use `extra="forbid"`.
2. **Subprocess timeouts.** Every `gh`/`git` call has a timeout (120 s API, 600 s clone/fetch, configurable); `TimeoutExpired` → `GitHubError`; env sets `GIT_TERMINAL_PROMPT=0`, `GH_PROMPT_DISABLED=1`. Test with a hanging fake.
3. **Safe restart and rollback.**
   - The restart Note lists running Sessions and offers **Restart when idle** (Core stops starting Steps; restarts when none run) alongside **Restart now** and **Not now**.
   - Before exiting, a **pre-flight** `python -m core --check` loads config and manifests, migrates a *copy* of `core.db`, and builds Core without serving. On failure: `git reset --hard` to the pre-pull commit, `CoreRestartFailed` Note, keep running.
   - One `deploy/update.sh` used by both `install.sh` and the restart path (removes the duplication `test_deploy` enforces). `install.sh` writes a commented-out `config.toml`, not a copy of every default.
   - **Rollback:** after a successful start Core records `last-good` (commit + migration revision) in the runtime dir. The unit gets `StartLimitBurst=5`/`StartLimitIntervalSec=120` and `OnFailure=robot-core-rollback.service`, which checks out `last-good`, restores `core.db.pre-<rev>` if a migration ran since, and starts Core.
4. **Subscriber escape hatch, health and logging.**
   - Owner Request `SubscriberSkipRequested(subscriber, fact_id)`: appends `SubscriberSkipped(subscriber, fact_id, error)`, advances that cursor past the Fact, and resumes the subscriber. The banner offers "Skip this Fact" with the error shown.
   - The Notifier broadcasts when a subscriber stops (no banner lag).
   - `/api/health` adds `last_sweep_ok_at`, `last_sweep_error` and running Sessions with their age; the banner also shows a sweep failing for over 30 minutes.
   - `logging.basicConfig` (level, timestamp, logger name) in `core/__main__.py`.
5. **Backups.** `python -m core backup`: `sqlite3` online backup (`Connection.backup`) of `core.db` plus a tarball of `artifacts/`, into `backup_dir` (config; default `<runtime>/backups`, may point at a synced folder), keeping 14 days. A systemd user timer runs it nightly, installed by `install.sh`. `migrate` uses `Connection.backup` instead of `shutil.copy2`.

### Docs

- Architecture: §6 (Core derives a Request's gate — from the PR's files for merges, from the manifest for Step acceptance — via a pre-decision validator); §11 (runtime registration, app tables and projectors); §14 (app tables in `core.db` for now); §24 (updated shortcuts: app tables in `core.db`, UI renders details rather than Views, manifest steps checked not driven, restart drains/rolls back, backups local).
- `CLAUDE.md`: the spec doesn't define "the Desk" — fix the wording.

## Constraints

- One PR (#9); every commit passes `platform/check`; e2e suite green and stable (3 runs).
- Same tooling rules as v1 (ruff ALL, pyrefly, SQLAlchemy/Alembic, TDD).
- Owner-visible behaviour unchanged except: details rendering, the raise form built from `note_fields`, the restart Note's new response, the banner's skip action and sweep/session health.

## Left to the builder

Module layout inside `apps/development`; exact names of new Facts beyond those given; how `Detail` and `NoteField` are typed; the order of tasks (the split first, then the fixes); test structure; how `last-good` is stored; the rollback script's language (bash is fine).
