# Design: advance the Development app (PR9 follow-ups)

## Task 1: Add direct unit tests for plan_render and steps in the Development app

### Plan

1. Run the existing suite first (`pytest` from the repo root; testpaths and pythonpath are in the root `pyproject.toml`) to get a green baseline, and note the lint/type config (ruff, if configured) so new tests conform.
2. Write `apps/development/tests/test_plan_render.py`: pure unit tests of `render_plan_change`, with no database. Build `TaskRow` objects in memory and `PlanChange` objects via `PlanChange.model_validate` (or `DevPlanChange(...).to_core()`).
   - Empty change on tasks: plain list, no marks.
   - Empty task list with an empty change: empty string.
   - Tasks passed out of order are sorted by `position`.
   - Each op on its own: create (`+`), edit (`~`, with and without a new title), move (`↕`, with `after=None` meaning first), abandon (strikethrough with reason).
   - Create placement: `after=None` goes before the cleanup Task; with no cleanup Task, the next case covers it. `after=<id>`, and `after="new:<i>"` chained to an earlier create.
   - Combined marks on one line render in `MARK_ORDER` (`+`/`~`/`↕`) whatever the op order, e.g. edit then move gives `↕ ` after `~`.
   - Tasks already abandoned (`state == "abandoned"`) are hidden. A Task abandoned by the change is shown struck through. An abandoned Task is still a valid anchor for `after`.
   - A project revision adds the `**Title:**` / `**Goal:**` header, both with and without ops, and with an empty task list.
   - Error path: an op naming an unknown task id, or `after` naming an unknown ref, raises `StopIteration` (what `_index` does today). Pin it, or assert a clearer error if the minimal fix below applies. A create with `after=None` and no cleanup Task also raises `StopIteration`.
3. Write `apps/development/tests/test_steps.py`, covering `steps.py` directly:
   - `StepInput`: defaults; `to_json`/`from_json` round-trip with comments, QA, findings; `extra="forbid"` rejects unknown keys (`ValidationError`) in `StepInput`, `CommentRef` and `QA`; optional `path`/`line` default to None.
   - `_prompt_kind`: the project-plan, plan, cleanup-execute, ordinary execute and validate cases, using lightweight `StepRow`/`TaskRow` instances. Also check that each resulting name has a file in `prompts/` (guards against typos).
   - `DevelopmentSessions.spec` using the `dev` fixture and its walk helpers (`new_project`, `task_executing`, and so on). Check the prompt includes the input, the system prompt files, `cwd`, the Session `name` (`slug/project/plan-<id>` versus `slug/<position>/execute-<id>`), and a design doc read from the workdir when present versus empty when missing. Existing `test_context.py` covers rendering; this covers spec construction only.
   - `parse_outcome`: a Project Step gets `ProjectPlanOutcome`, a Task Step gets `TaskPlanOutcome`, and an invalid shape raises `OutcomeInvalid`. A project plan whose `plan_change` fails `plan_change_errors` raises `OutcomeInvalid` with the joined errors. An execute outcome with `status="failed"` or no `pr_number` skips the GitHub check. `_open_pr_url` raises `OutcomeInvalid` for a closed PR, a PR on another branch, and a missing PR (`GitHubError`). It raises `RuntimeError` when `github is None`. Skip cases `test_outcomes.py` already covers rather than repeating them.
   - `prepare_workdir`: a Project Step gets `worktrees/project-<id>` and a Task Step gets `worktrees/<task id>`, checked on the `fake_github` worktree. A Task with no branch raises `ValueError`. A `GitHubError` from `ensure_worktree` becomes `WorkdirFailed` (monkeypatch the tool method).
4. Reuse `conftest.py` fixtures (`dev`, `router`) and `manager_support.py` helpers instead of new fixtures. Add small local helpers only for the in-memory rows.
5. Do not change production behaviour. If a test exposes a real bug, make the minimal fix and note it in the PR description. Don't weaken a test to hide a bug.
6. Run the whole suite (`pytest`) plus the linters the repo configures, and confirm the existing tests still pass.

### Design

- **Two test files, matching the two modules.** The task names them. Tests for each module go in its own file, so a failure points at the module.
- **Pure tests for `plan_render`.** The module takes `TaskRow` and `PlanChange` and does no I/O, so in-memory rows are fastest and most precise. The manager tests already render through a database, so these add direct coverage of ordering, marks and edge cases without that overhead. The `TaskRow`s only need `id`, `title`, `position`, `task_type` and `state`. If SQLAlchemy models won't construct unattached, I'll use that constructor anyway, because they are plain mapped classes.
- **Database-backed tests for `steps`.** `spec`, `parse_outcome` and `prepare_workdir` read rows, so they use the existing `dev` fixture, with `fake_github` for the PR and worktree paths. This uses the real Core, as the existing tests do.
- **Private helpers (`_prompt_kind`, `_apply`, `_index`).** `_prompt_kind` is tested directly because it is a small pure routing function. `_apply` and `_index` are tested only through `render_plan_change`.
- **Pin current behaviour, don't redesign it.** Unknown-ref errors in `plan_render` are currently bare `StopIteration`. In practice, `plan_change_errors` validates a change before it is rendered, so this is unreachable. The tests pin the behaviour and a comment says why. I would not treat it as a bug and would leave production untouched. A fix is warranted only for a genuine wrong output, such as a mis-ordered or mislabelled line.
- **Scope.** Avoid duplicating `test_outcomes.py` and `test_context.py`, and cover only what they leave out.

### As built

- `apps/development/tests/test_plan_render.py` is as planned: pure tests, in-memory `TaskRow`s, unknown refs pinned as `StopIteration`.
- The steps tests live in `apps/development/tests/test_development_steps.py`, **not** `test_steps.py` as planned. The test directories have no `__init__.py`, so `platform/tests/work/test_steps.py` has the same basename and pytest fails collection of the whole suite with an "import file mismatch".
- No production code changed and no bug was found. `ROBOT_STEP_ID`/`ROBOT_SESSION_ID` in the environment make the unrelated `test_harness_normal_session` fail, so run the check with them unset when inside a Session.
