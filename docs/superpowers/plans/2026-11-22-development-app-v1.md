# Development app v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the seed of Core plus the Development app. The owner raises a Note, and the app carries a Project from a plan, through per-Task plan → execute → validate → merge, to completion, with every gate answered in a localhost Inbox.

**Architecture:**
- **Core process:** one Python process (FastAPI + asyncio). Every instruction is a Request, a kind of Fact on one append-only log in SQLite. Policy decides each Request: capability scope, plus autonomy when the Request names a gate. A declared handler appends the result Facts. Projectors keep the State tables in step in the same transaction.
- **Subscribers** react to Facts through cursors. The main one is the Development Manager, which is fixed code that decides and delegates.
- **Sessions** are `pi --mode rpc` processes in git worktrees.
- **GitHub** is reached through `gh`, both as a Tool and as a Source.
- **UI:** a Vite/React app served by Core.

**Tech Stack:** Python ≥3.14, uv workspace, FastAPI, uvicorn, SQLAlchemy 2.0 (typed ORM, sync), Alembic, Pydantic 2, PyYAML, pytest, pytest-asyncio, Ruff, Pyrefly; Node 24, Vite, React 18, TypeScript, react-markdown, openapi-typescript, vitest.

**Spec:** `docs/superpowers/specs/2026-11-22-development-app-v1-design.md` (the "design"). Read it before any task. Section names below refer to it.

## Global Constraints

- **Branch and PR:** everything ships as **one PR** against `main`, from branch `robbie-sp/factory-plan`. Commit after each task, using the author identity of the existing commits (`Rob Spaul <13321909+robbie-sp@users.noreply.github.com>`, set per commit with `-c user.name -c user.email`; never edit git config).
- **Python package names:** `core` (in `platform/`) and `development` (in `apps/development/`). Never name a package `platform`.
- **One subpackage per Core component** under `platform/core/`: `history`, `route`, `policy`, `registry`, `inbox`, `work`, `sources`, `tools`, `client`, `notifier`.
- **Vocabulary is the design's** (§ Concepts added or refined): Fact, Request, gate, Step, Note, item, originator, trust level, principal, projection.
  - Use no synonyms: no "action" for gate, "material" for item, "phase" for Step, "brief" for context, or "close" for clear (Notes are *cleared*).
  - Fact type names are past tense; Request type names end in `Requested`.
  - **Principals:** `owner`, `manager:development`, `core:<component>`.
- **Ruff:** `select = ["ALL"]`.
  - Global ignores: `D100 D104 D105 D107 D203 D213 COM812 ISC001 S603 S607 TD002 TD003 FIX002 CPY001`.
  - Per-file: `tests/**` → `S101 D PLR2004 ANN SLF001 INP001 ARG`; `platform/migrations/**` → `D INP001`; `platform/core/client/**` → `B008`.
- **Pyrefly:** project-wide, no errors.
- **Fail loudly** (architecture §2): no defensive `None` handling inside the system, and no catch-and-continue except where a task says so.
- **Config values** (design § Configuration), copied exactly: `port = 8765`, `runtime_dir = "~/.local/share/robot"`, `owner_github_login = "robbie-sp"`, `repos = ["robbie-sp/robot"]`, `max_sessions = 2`, `github_sweep_minutes = 10`, `session_timeout_minutes = 120`, `validate_max_rounds = 2`, `merge_method = "squash"`, `pi_args = []`. Implementation additions: `core_repo = "robbie-sp/robot"` (the repo Core itself runs from; only its `platform/` is guarded by `merge_platform_pr`, and only its merges prompt a restart), `pi_command = ["pi"]`, `gh_bin = "gh"`, `git_remote_template = "https://github.com/{repo}.git"`, `apps_dir` (default: `<repo root>/apps`), `checkout_dir` (default: `~/robot-core`).
- **Gates:** `change_project_plan`, `accept_task_plan`, `merge_pr`, `merge_platform_pr`. `merge_platform_pr` is pinned at `always_ask`.
- **Self-echo marker:** `<!-- robot-agent -->`.
- **Branch name per Task:** `dev/<project-slug>/<position>-<task-slug>`. Design doc path: `docs/projects/<project-slug>/design.md`.
- **The check script** is `platform/check`. Every task ends with it passing.

## Review Focus

Each of these is pinned by a test in the owning task:

1. **The owner answers a Note that was already cleared,** because a PR comment cleared it seconds earlier. Expect a 409 and no Request decided twice (Task 4 `test_answer_cleared_note_rejected`, Task 12 `test_answer_cleared_note_409`).
2. **Core merges a PR itself, then a later sweep sees the PR as merged.** Expect no second `TaskCompleted` and no duplicate Info Note (Task 7 `test_sweep_dedupes_items`, Task 11 `test_merged_item_after_core_merge_ignored`).
3. **pi emits a JSON record containing U+2028, or exits without `agent_settled`.** Expect framing to hold, and the Step to fail rather than hang (Task 9 `test_framing_unicode_separator`, `test_exit_without_settled_fails_step`).
4. **The owner raises a Note about a Project that is done or abandoned.** Expect a 400 that says so (Task 4 `test_owner_note_inactive_project_rejected`).
5. **Two Projects have Steps pending with `max_sessions = 2` and a third is waiting.** Expect never more than 2 Sessions, and never 2 in one Project (Task 9 `test_runner_respects_limits`).

---

### Task 1: Workspace, tooling, config, database and the check script

**Files:**
- Create: `pyproject.toml` (uv workspace root: members `platform`, `apps/development`; dev group: pytest, pytest-asyncio, ruff, pyrefly, httpx; ruff and pyrefly config per Global Constraints).
- Create: `platform/pyproject.toml` (package `core`: fastapi, uvicorn[standard], sqlalchemy>=2.0, alembic, pydantic>=2, pyyaml).
- Create: `apps/development/pyproject.toml` (package `development`, depends on `core`).
- Create: `platform/core/__init__.py`, `platform/core/config.py`, `platform/core/db.py`, `platform/core/schema.py`.
- Create: `platform/alembic.ini`, `platform/migrations/env.py`, `platform/migrations/script.py.mako`, `platform/migrations/versions/` (empty).
- Create: `platform/check` (executable bash).
- Create: `apps/development/development/__init__.py`.
- Modify: `.gitignore` (add `node_modules/`, `platform/ui/dist/`, `.pytest_cache/`, `.ruff_cache/`).
- Create: root `conftest.py` (shared fixtures for both packages). Pytest config goes in the root `pyproject.toml`: `testpaths = ["platform/tests", "apps/development/tests"]`, `pythonpath = ["platform/tests"]` (so `import fakes` works everywhere), `asyncio_mode = "auto"`. Ruff per-file ignores for `conftest.py` are the same as for `tests/**`.
- Test: `platform/tests/test_config.py`, `platform/tests/test_db.py`.

**Interfaces:**
- Produces:
  - `core.config.Config` (Pydantic): fields per Global Constraints; `runtime_dir`, `apps_dir` and `checkout_dir` are `Path`, with `~` expanded.
  - `core.config.load_config(path: Path | None = None) -> Config`: default `~/.config/robot/config.toml`. A missing file means defaults. Uses `tomllib`.
  - `core.db.Base(DeclarativeBase)`.
  - `core.db.make_engine(db_path: Path) -> Engine`: SQLite, `PRAGMA foreign_keys=ON` and `journal_mode=WAL` on connect.
  - `core.db.Waker` (Protocol): `def wake(self) -> None`.
  - `core.db.transaction(engine: Engine, waker: Waker | None = None) -> ContextManager[Session]`: commits on exit, then calls `waker.wake()`; rolls back on exception.
  - `core.db.migrate(db_path: Path) -> None`: if the file exists and is behind head, copies it to `core.db.pre-<current_rev>`, then runs `alembic upgrade head` programmatically.
  - `core.schema`: imports every model module. Later tasks append an import line here so `Base.metadata` is complete for Alembic.
  - Test fixture `engine` in root `conftest.py`: a migrated temp `core.db`. Later tasks add their shared fixtures (`router`, `fake_github`) to the same file.

- [ ] **Step 1: Write failing tests.**

```python
# test_config.py
def test_defaults_when_file_missing(tmp_path):
    c = load_config(tmp_path / "none.toml")
    assert c.port == 8765 and c.max_sessions == 2 and c.github_sweep_minutes == 10
    assert c.validate_max_rounds == 2 and c.merge_method == "squash"
    assert c.runtime_dir == Path("~/.local/share/robot").expanduser()

def test_file_overrides(tmp_path):
    p = tmp_path / "c.toml"; p.write_text('max_sessions = 1\nrepos = ["a/b"]\n')
    c = load_config(p)
    assert c.max_sessions == 1 and c.repos == ["a/b"]

# test_db.py
def test_transaction_commits_and_wakes(tmp_path):
    woke = []
    class W:
        def wake(self): woke.append(1)
    eng = make_engine(tmp_path / "x.db")
    with transaction(eng, W()) as db:
        db.execute(text("create table t (a int)"))
    assert woke == [1]

def test_transaction_rolls_back(tmp_path): ...  # raise inside; no wake; table insert absent

def test_migrate_on_fresh_file_creates_db(tmp_path):
    migrate(tmp_path / "core.db"); assert (tmp_path / "core.db").exists()
```

- [ ] **Step 2: Run** `uv run pytest platform/tests -q`. Expected: FAIL (imports missing).
- [ ] **Step 3: Implement** `config.py`, `db.py`, `schema.py`, Alembic env (`target_metadata = Base.metadata` after `import core.schema`; `render_as_batch=True` for SQLite), and both pyprojects.
- [ ] **Step 4: Write `platform/check`.** Exit non-zero on the first failure. It runs, in order:
  1. `uv run ruff check .`
  2. `uv run ruff format --check .`
  3. `uv run pyrefly check`
  4. `uv run pytest -q`
  5. `uv run alembic -c platform/alembic.ini check` (skip with a message until the first revision exists)
  6. `[ -d platform/ui ] && (cd platform/ui && npm ci --silent && npm run check)` (added in Task 13)
- [ ] **Step 5: Run** `uv sync && platform/check`. Expected: all pass.
- [ ] **Step 6: Commit** `feat(core): workspace, config, db, check script`.

---

### Task 2: history — the log, projectors, bus, subscribers

**Files:**
- Create: `platform/core/history/__init__.py`, `facts.py`, `models.py`, `log.py`, `bus.py`, `subscribers.py`.
- Create: migration `platform/migrations/versions/0001_history.py`: tables `facts` and `cursors`, plus SQLite triggers `facts_no_update` / `facts_no_delete` that `RAISE(ABORT, 'facts are append-only')`.
- Modify: `platform/core/schema.py`.
- Test: `platform/tests/history/test_log.py`, `test_subscribers.py`, `test_bus.py`.

**Interfaces:**
- Produces:
  - `core.history.FactPayload(BaseModel)`: frozen. `__init_subclass__` registers each concrete subclass in `FACT_TYPES: dict[str, type[FactPayload]]` keyed by class name. A duplicate name raises `ValueError`.
  - `core.history.FactContext(BaseModel)`: `principal: str`, `app: str | None = None`, `project_id: int | None = None`, `task_id: int | None = None`, `step_id: int | None = None`, `request_id: int | None = None`.
  - `core.history.FactRow` (ORM, table `facts`): `id`, `type`, `at` (UTC), `principal`, `app`, `project_id`, `task_id`, `step_id`, `request_id`, `payload` (JSON).
  - `core.history.CursorRow` (table `cursors`): `subscriber` (pk), `fact_id`.
  - `core.history.append(db: Session, payload: FactPayload, ctx: FactContext) -> FactRow`: inserts and flushes, then runs every projector registered for `type(payload)` in registration order, and returns the row.
  - `core.history.register_projector(payload_type: type[P], fn: Callable[[Session, FactRow, P], None]) -> None`, and the decorator form `core.history.projector(payload_type)`. **Projectors register at import time** (module level in each component's `projectors.py`, imported by its package `__init__`), so they're global and registered once. **Handlers register per `Router`** through each component's `register()`. This keeps per-test Routers from double-applying projectors.
  - `core.history.payload_of(row: FactRow) -> FactPayload`.
  - `core.history.facts_after(db: Session, fact_id: int, limit: int = 200) -> list[FactRow]`.
  - `core.history.ctx_of(row: FactRow, principal: str, *, request_id: int | None = None) -> FactContext`: copies `app`, `project_id`, `task_id` and `step_id`.
  - `core.history.Bus`: `wake() -> None`; `async wait(after: int) -> int`. It keeps a generation counter: `wait` returns once the generation is greater than `after`, so wakes are never lost.
  - `core.history.Subscriber` (Protocol): `name: str`; `def handle(self, db: Session, fact: FactRow) -> None`.
  - `core.history.SubscriberRunner(engine, bus, subscribers)`:
    - `catch_up(sub) -> int` (sync): in one transaction per Fact, calls `handle` and advances the cursor; returns the count.
    - `async run() -> None`: one task per subscriber, catching up after each wake.
    - `stopped: dict[str, str]`: a subscriber that raises is recorded here with the exception text, and stops at that Fact.

- [ ] **Step 1: Write failing tests.**

```python
class Thing(FactPayload): n: int
def test_append_assigns_id_and_runs_projector(engine):
    seen = []; register_projector(Thing, lambda db, row, p: seen.append((row.id, p.n)))
    with transaction(engine) as db: row = append(db, Thing(n=3), FactContext(principal="owner"))
    assert seen == [(row.id, 3)] and row.type == "Thing"

def test_facts_are_append_only(engine):
    ...  # append, then UPDATE facts → sqlalchemy.exc.IntegrityError/OperationalError matching "append-only"; DELETE likewise

def test_duplicate_fact_type_name_rejected(): ...  # defining a second class named Thing raises ValueError

def test_subscriber_cursor_advances_with_its_writes(engine):
    # subscriber appends Echo for each Thing; after catch_up: one Echo per Thing, cursor == last fact id,
    # second catch_up returns 0 for the Things (Echoes are handled once and ignored)

def test_subscriber_error_stops_at_fact(engine):
    # handle raises on the 2nd fact: catch_up raises; cursor == 1st fact id; first fact's writes committed

async def test_bus_wait_does_not_miss_wake():
    b = Bus(); g = b.generation; b.wake(); assert await asyncio.wait_for(b.wait(g), 1) > g
```

- [ ] **Step 2: Run** `uv run pytest platform/tests/history -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the files above. In the projector registry, a `type` with no projector is fine.
- [ ] **Step 4: Run** `platform/check`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(history): append-only log, projectors, bus, subscribers`.

---

### Task 3: policy and route

**Files:**
- Create: `platform/core/policy/__init__.py`, `scope.py`, `models.py`, `autonomy.py`, `decide.py`.
- Create: `platform/core/route/__init__.py`, `requests.py`, `facts.py`, `models.py`, `router.py`.
- Create: migration `0002_policy_route.py` (tables `autonomy` and `requests`).
- Modify: `platform/core/schema.py`.
- Modify: root `conftest.py`: fixture `router` = `Router(Policy())` with nothing registered. Later tasks' tests call their component's `register()` on it.
- Test: `platform/tests/policy/test_scope.py`, `test_autonomy.py`, `platform/tests/route/test_router.py`.

**Interfaces:**
- Consumes: Task 2 `append`, `FactPayload`, `FactContext`, `FactRow`, `ctx_of`, `register_projector`.
- Produces:
  - `core.policy.SCOPE: dict[str, frozenset[str]]`, with exactly these entries ("manager:*" matches any principal starting `manager:`):

    ```python
    SCOPE = {
      "NoteRaiseRequested": {"owner", "manager:*"}, "NoteAnswerRequested": {"owner"},
      "NoteClearRequested": {"manager:*"}, "ProjectCreateRequested": {"manager:*"},
      "StepStartRequested": {"manager:*"}, "ProjectPlanChangeRequested": {"manager:*"},
      "TaskPlanAcceptRequested": {"manager:*"}, "PrMergeRequested": {"manager:*"},
      "RequestWithdrawRequested": {"manager:*"}, "TaskBlockRequested": {"manager:*"},
      "TaskUnblockRequested": {"manager:*"}, "TaskAbandonRequested": {"owner", "manager:*"},
      "TaskCompleteRequested": {"manager:*"}, "ProjectAbandonRequested": {"owner", "manager:*"},
      "ProjectCompleteRequested": {"manager:*"}, "SweepRequested": {"owner", "core:sources"},
      "ItemsMarkHandledRequested": {"manager:*"}, "CoreRestartRequested": {"owner"},
    }
    ```

  - `core.policy.in_scope(principal: str, request_type: str) -> bool`: an unknown type raises `KeyError`.
  - `core.policy.ScopeDenied(Exception)`.
  - `core.policy.Level = Literal["always_ask", "act_and_report", "act_silently"]`.
  - `core.policy.PINNED_GATES = frozenset({"merge_platform_pr"})`.
  - `core.policy.AutonomyRow` (table `autonomy`): `app`, `gate`, `level`, `pinned`.
  - `core.policy.seed(db, app: str, defaults: Mapping[str, Level]) -> None`: inserts missing rows only. A row is `pinned` iff its gate is in `PINNED_GATES`, and a pinned row is forced to `always_ask`.
  - `core.policy.level(db, app: str, gate: str) -> Level`.
  - `core.policy.set_level(db, app, gate, level) -> None`: raises `PolicyRefused` if the row is pinned and the level isn't `always_ask`, or if the level is above `always_ask` and `has_verification_set(app, gate)` is false. In v1 `has_verification_set` always returns `False`.
  - `core.policy.Decision(BaseModel)`: `outcome: Literal["allow", "hold"]`, `level: Level | None`.
  - `core.policy.Policy.decide(self, db, principal: str, app: str | None, request_type: str, gate: str | None) -> Decision`:
    - out of scope → raises `ScopeDenied`;
    - `principal == "owner"` or `gate is None` → `allow`;
    - otherwise by level: `always_ask` → `hold`, any other level → `allow`.
  - `core.route.Request(FactPayload)`: `def gate(self) -> str | None` returns `None`; subclasses override it.
  - Decision Facts in `core.route.facts`:
    - `RequestAllowed(request_id: int, gate: str | None, level: str | None)`
    - `RequestHeld(request_id: int, gate: str)`
    - `RequestApproved(request_id: int)`
    - `RequestDeclined(request_id: int, response: str, text: str | None)`
    - `RequestWithdrawn(request_id: int, reason: str)`
  - Request `RequestWithdrawRequested(request_id: int, reason: str)`; its handler is the route itself.
  - `core.route.RequestRow` (table `requests`): `id` (= Fact id), `type`, `principal`, `app`, `gate`, `state`, `note_id`. Its projector sets `state` from the decision Facts and to `done` after dispatch.
  - `core.route.Handler = Callable[[Session, FactRow, Request], None]`.
  - `core.route.Router(policy: Policy)`:
    - `register(request_type: type[Request], handler: Handler) -> None`: a duplicate raises.
    - `submit(db, request: Request, ctx: FactContext) -> Literal["allowed", "held"]`:
      1. The scope check runs *before* anything is appended; denial raises `ScopeDenied` and logs nothing.
      2. Appends the Request, then the decision Fact.
      3. If allowed, dispatches to the handler.
    - `approve(db, request_id: int) -> None`: the Request must be `held`, otherwise raises `RequestNotHeld`. Appends `RequestApproved`, then dispatches.
    - `decline(db, request_id, response: str, text: str | None) -> None`: must be `held`.
    - `withdraw(db, request_id, reason: str) -> None`: must be `held`.
    - `assert_complete() -> None`: raises if any `SCOPE` key lacks a registered handler. Used by the wiring test in Task 8.
  - `core.route.set_note(db, request_id: int, note_id: int) -> None`: records which Note holds a Request.

- [ ] **Step 1: Write failing tests.** `test_router.py` defines throwaway `Requested` types and patches `SCOPE` via `monkeypatch.setitem`.

```python
def test_out_of_scope_raises_and_logs_nothing(engine, router): ...  # ScopeDenied; facts table empty
def test_ungated_request_allowed_and_dispatched(engine, router):
    # submit → "allowed"; facts types == [XRequested, RequestAllowed, <handler's result>]; RequestRow.state == "done"
def test_gated_always_ask_held(engine, router):  # seed gate always_ask; submit → "held"; no dispatch; state "held"
def test_owner_never_held(engine, router): ...
def test_approve_dispatches_once(engine, router): ...  # approve → handler called; approve again → RequestNotHeld
def test_decline_and_withdraw_require_held(engine, router): ...
def test_act_and_report_allowed_with_level(engine, router): ...  # RequestAllowed.level == "act_and_report"
# test_autonomy.py
def test_seed_inserts_missing_only(engine): ...  # change a row, seed again → unchanged
def test_platform_gate_pinned(engine):
    seed(db, "development", {"merge_platform_pr": "always_ask"})
    with pytest.raises(PolicyRefused): set_level(db, "development", "merge_platform_pr", "act_silently")
def test_floor_without_verification_set(engine):  # set_level(... "merge_pr", "act_and_report") → PolicyRefused
```

- [ ] **Step 2: Run** `uv run pytest platform/tests/policy platform/tests/route -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the files above.
- [ ] **Step 4: Run** `platform/check`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(policy,route): capability scope, gates, Request handling`.

---

### Task 4: inbox

**Files:**
- Create: `platform/core/inbox/__init__.py`, `models.py`, `notes.py` (Requests and Facts), `handlers.py`, `register.py`.
- Create: migration `0003_inbox.py`.
- Modify: `schema.py`.
- Test: `platform/tests/inbox/test_inbox.py`.

**Interfaces:**
- Consumes: Router (`register`, `approve`, `decline`, `set_note`), `append`, `register_projector`.
- Produces:
  - `core.inbox.Kind = Literal["decide", "review", "steer", "authorise", "do", "info"]`.
  - `core.inbox.NoteResponse(BaseModel)`: `id: str`, `label: str`, `takes_text: bool = False`.
  - `core.inbox.FRONT_DOOR_APP = "development"`: v1's fixed-code front door.
  - `NoteRaiseRequested(kind: Kind | None, title: str, body_md: str, responses: list[NoteResponse] = [], priority: Literal["high", "normal", "low"] = "normal", provenance: dict[str, str] = {}, project_id: int | None = None, task_id: int | None = None, request_id: int | None = None, target_repo: str | None = None, target_project_id: int | None = None)`.
  - `NoteRaised(note_id: int, raised_by: str, app: str, kind: Kind | None, title: str, body_md: str, responses: list[NoteResponse], priority: str, provenance: dict[str, str], project_id: int | None, task_id: int | None, request_id: int | None, target_repo: str | None, target_project_id: int | None)`.
  - `NoteAnswerRequested(note_id: int, response: str, text: str | None = None)` → `NoteAnswered(note_id: int, response: str, text: str | None)`.
  - `NoteClearRequested(note_id: int, reason: str, link: str | None = None)` → `NoteCleared(note_id: int, reason: str, link: str | None)`.
  - `NoteRow` (table `notes`): the design's columns, plus `target_repo`, `target_project_id`, `link`.
  - Errors:
    - `NoteNotOpen(Exception)`;
    - `InvalidNoteResponse(ValueError)`;
    - `InvalidOwnerNote(ValueError)`: an owner Note needs exactly one of `target_repo` / `target_project_id`; the repo must be in `config.repos`; the Project must be `active`. The projects table comes in Task 5, so this check takes a callable `project_is_active: Callable[[Session, int], bool]` injected at registration.
  - `core.inbox.register(router: Router, repos: list[str], project_is_active: Callable[[Session, int], bool]) -> None`.
  - **Answer handler:**
    1. Validates that the Note is open and the response is one of its own (text required iff `takes_text`).
    2. Appends `NoteAnswered`.
    3. If `note.request_id` is set: `response == "approve"` → `router.approve`; otherwise `router.decline(response, text)`.
  - **Raise handler:**
    - `app` = `ctx.app`, or `FRONT_DOOR_APP` when the principal is `owner`.
    - If `request_id` is set, it calls `set_note`.
    - An owner Note is stored with `kind = None` and state `open`. It leaves `open` when the Manager clears it with a link.

- [ ] **Step 1: Write failing tests.**

```python
def test_manager_raises_review_note(engine, router): ...  # state open, kind review, app development
def test_session_principal_cannot_raise(engine, router): ...  # principal "core:work" → ScopeDenied (Invariant 1)
def test_answer_approve_approves_held_request(engine, router): ...  # held gated Request → RequestApproved fact
def test_answer_request_changes_declines_with_text(engine, router): ...
def test_answer_needs_text_when_response_takes_text(engine, router): ...  # InvalidNoteResponse
def test_answer_cleared_note_rejected(engine, router): ...  # clear then answer → NoteNotOpen; RequestRow still "withdrawn"
def test_owner_note_routed_to_front_door(engine, router): ...  # app == "development"
def test_owner_note_inactive_project_rejected(engine, router): ...  # project_is_active→False → InvalidOwnerNote
def test_owner_note_needs_exactly_one_target(engine, router): ...
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(inbox): Notes, answers deciding held Requests, front door`.

---

### Task 5: work — Projects, Tasks, Steps, Sessions

**Files:**
- Create: `platform/core/work/__init__.py`; `projects/`, `tasks/` and `steps/` (each with `models.py`, `facts.py`, `projectors.py`); `plan_change.py`; `handlers.py`; `register.py`; `sessions/__init__.py`, `sessions/models.py`, `sessions/facts.py`.
- Create: migration `0004_work.py`.
- Modify: `schema.py`.
- Test: `platform/tests/work/test_projects.py`, `test_plan_change.py`, `test_steps.py`, `test_tasks.py`.

**Interfaces:**
- Consumes: Router, `append`, `register_projector`, the route decision Facts (for Step `held`/`done` projections).
- Produces:
  - **ORM rows** (design § Projections): `ProjectRow`, `TaskRow`, `StepRow`, `SessionRow`.
    - `TaskRow` adds `validate_failures: int`; `ProjectRow` adds `consecutive_failures: int`.
    - `StepKind = Literal["plan", "execute", "validate"]`.
    - Step `state`: `pending`·`active`·`held`·`done`·`failed`·`interrupted`.
  - **Requests:**
    - `ProjectCreateRequested(repo: str, base_branch: str, title: str, goal: str, slug: str, owner_note_id: int | None)`
    - `StepStartRequested(kind: StepKind, project_id: int, task_id: int | None, input: dict[str, JsonValue])`
    - `ProjectPlanChangeRequested(project_id: int, step_id: int, change: PlanChange, summary: str, breakdown: bool)`, gate `change_project_plan`
    - `TaskPlanAcceptRequested(task_id: int, step_id: int, commit_sha: str, section_md: str, summary: str)`, gate `accept_task_plan`
    - `TaskBlockRequested(task_id: int, blocked_on: Literal["owner", "world"], reason: str)`
    - `TaskUnblockRequested(task_id: int)`
    - `TaskAbandonRequested(task_id: int, reason: str)`
    - `TaskCompleteRequested(task_id: int, pr_number: int, touched_core: bool)`
    - `ProjectAbandonRequested(project_id: int, reason: str)`
    - `ProjectCompleteRequested(project_id: int)`
  - **Facts:**
    - `ProjectCreated(project_id, repo, base_branch, title, goal, slug)`
    - `ProjectRevised(project_id, title, goal)`
    - `ProjectPlanChanged(project_id, step_id)`
    - `ProjectAbandoned(project_id, reason)`
    - `ProjectCompleted(project_id)`
    - `TaskCreated(task_id, project_id, task_type, title, description, position)`
    - `TaskEdited(task_id, title, description)`
    - `TaskMoved(task_id, after_task_id: int | None)`
    - `TaskAbandoned(task_id, reason, by: str)`
    - `TaskActivated(task_id, branch)`
    - `TaskBlocked(task_id, blocked_on, reason)`
    - `TaskUnblocked(task_id)`
    - `TaskPlanAccepted(task_id, commit_sha)`
    - `TaskPrRecorded(task_id, pr_number, pr_url)`
    - `TaskCompleted(task_id, pr_number, touched_core: bool)`
    - `StepCreated(step_id, kind, project_id, task_id, input)`
    - `StepActivated(step_id)`
    - `StepDone(step_id, result: dict[str, JsonValue])`
    - `StepFailed(step_id, error: str)`
    - `StepInterrupted(step_id)`
    - `SessionStarted(session_id, step_id)`
    - `SessionEnded(session_id, outcome: dict[str, JsonValue], tokens: int | None, cost_usd: float | None)`
    - `SessionFailed(session_id, error: str, tokens: int | None, cost_usd: float | None)`
    - `SessionInterrupted(session_id)`
  - **Plan change** (`core.work.plan_change`):
    - Ops (discriminated on `op`):
      - `CreateOp(op: Literal["create"], title, description, after: int | str | None)`. `after` is a task id, `"new:<i>"` (an earlier create op by index), or `None` (just before the cleanup Task).
      - `EditOp(op: Literal["edit"], task_id, title: str | None, description: str | None)`
      - `MoveOp(op: Literal["move"], task_id, after: int | None)` (`None` = first)
      - `AbandonOp(op: Literal["abandon"], task_id, reason)`
    - `ProjectRevision(title: str, goal: str)`.
    - `PlanChange(project: ProjectRevision | None = None, ops: list[PlanOp] = [])`, with `is_empty -> bool`.
    - `plan_change_errors(db, project_id: int, change: PlanChange) -> list[str]`: ops may touch only `ready` Tasks of that Project, never `task_type == "cleanup"`, and `after` references must be valid.
  - **`slugify(text: str, max_len: int = 40) -> str`** in `core.work`.
  - **`project_is_active(db, project_id) -> bool`**, passed to inbox registration from Task 8 on.
  - **`GitHubCloser`** (Protocol): `def pr_close(self, repo: str, number: int) -> None`.
  - **`core.work.register(router: Router, github: GitHubCloser) -> None`.** Handlers:
    - **ProjectCreate:** `ProjectCreated` plus `TaskCreated` for the cleanup Task (`task_type="cleanup"`, title "Clean up design documents", description "Delete docs/projects/<slug>/ after moving what must last into code or long-lived documents.").
    - **StepStart:** `StepCreated` (state `pending`). If the Task is `ready`, also `TaskActivated` with the branch `dev/<slug>/<position>-<slugify(title)>`.
    - **ProjectPlanChange:** re-checks `plan_change_errors` and raises `PlanChangeInvalid` if there are any. Appends op Facts in order, `ProjectRevised` if a revision was given, then `ProjectPlanChanged`.
    - **TaskPlanAccept:** `TaskPlanAccepted`.
    - **Block / Unblock:** their Facts. Unblock raises `TaskNotBlocked` unless the Task is `blocked`; callers check first.
    - **TaskAbandon:** if the PR is open, calls `github.pr_close`; then `TaskAbandoned(by=ctx.principal)`.
    - **TaskComplete:** `TaskCompleted`.
    - **ProjectAbandon:** abandons every open Task (closing PRs), then `ProjectAbandoned`.
    - **ProjectComplete:** `ProjectCompleted`.
  - **Projectors keep counters:**
    - `StepFailed` increments the Task's `consecutive_failures` (or the Project's, for a Project Step); `StepDone` resets it; `StepInterrupted` leaves it alone.
    - `StepDone` on a validate Step with `result["verdict"] == "fail"` increments `validate_failures`; `"pass"` resets it to 0; `TaskPlanAccepted` and any `PrMergeRequested` (registered in Task 6) reset it.
    - Route decisions with a `step_id`: `RequestHeld` → Step `held`; `RequestApproved` / `Declined` / `Withdrawn` → Step `done`.
    - Positions: the cleanup Task is always last; moves renumber densely.

- [ ] **Step 1: Write failing tests.**

```python
def test_create_project_adds_cleanup_task_last(engine, router): ...
def test_plan_change_create_edit_move_abandon(engine, router):
    # apply change with 3 creates (one after "new:0"), edit, move, abandon; positions dense, cleanup last
def test_plan_change_rejects_started_task(engine, router):  # task active → plan_change_errors non-empty; handler raises
def test_plan_change_rejects_cleanup_ops(engine, router): ...
def test_step_start_activates_ready_task_with_branch(engine, router):
    # task "Session console" pos 1 in project slug "attended" → branch "dev/attended/1-session-console"
def test_held_gate_marks_step_held_and_approve_done(engine, router): ...
def test_failure_counters(engine, router): ...  # StepFailed ×2 → 2; StepDone → 0; StepInterrupted → unchanged
def test_validate_failures_counter(engine, router): ...
def test_abandon_closes_open_pr(engine, router): ...  # fake closer records (repo, n)
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(work): Projects, Tasks, Steps, Sessions, plan changes`.

---

### Task 6: tools.github — the GitHub Tool, fake gh, merge handler

**Files:**
- Create: `platform/core/tools/__init__.py`, `tools/github/__init__.py`, `tool.py`, `gh_cli.py`, `register.py`.
- Create: `platform/tests/fakes/__init__.py`, `platform/tests/fakes/github_state.py`, `platform/tests/fakes/bin/gh` (executable Python script).
- Test: `platform/tests/tools/test_gh_cli.py`, `test_merge_handler.py`.

**Interfaces:**
- Consumes: `Router`, the work Facts `TaskCompleted`, and `TaskRow` / `ProjectRow`.
- Produces:
  - `PrState(BaseModel)`: `number`, `url`, `state: Literal["open", "merged", "closed"]`, `head_ref`, `base_ref`, `merged_by: str | None`.
  - `RemoteComment(BaseModel)`: `external_id`, `kind: Literal["pr_comment", "review_comment", "review"]`, `author`, `body`, `url`, `path: str | None`, `line: int | None`.
  - `GitHubError(Exception)`.
  - `GitHubTool` (Protocol, which satisfies work's `GitHubCloser`):
    - `ensure_clone(repo) -> Path`
    - `fetch(repo) -> None`
    - `ensure_worktree(repo, path: Path, branch: str | None, base: str) -> None`: `branch=None` means detached and hard-reset to `origin/<base>`. An existing branch is checked out; a new one is created from `origin/<base>` and pushed with `-u` on first push by the agent.
    - `pr_view(repo, number) -> PrState`
    - `pr_files(repo, number) -> list[str]`
    - `pr_merge(repo, number, method: str) -> None`
    - `pr_close(repo, number) -> None`
    - `pr_comments(repo, number) -> list[RemoteComment]`
  - `GhCli(runtime_dir: Path, gh_bin: str, remote_template: str)`:
    - Clones live at `<runtime>/repos/<owner>/<name>`.
    - Exact `gh` invocations:
      - `pr view N -R repo --json number,url,state,headRefName,baseRefName,mergedBy` (states `OPEN`/`MERGED`/`CLOSED` lower-cased; `mergedBy.login`)
      - `pr view N -R repo --json files` (`files[].path`)
      - `pr merge N -R repo --<method> --delete-branch`
      - `pr close N -R repo`
      - `api --paginate repos/{repo}/issues/{n}/comments`, `.../pulls/{n}/comments`, `.../pulls/{n}/reviews` (reviews with an empty body are skipped)
    - External ids: `issue-comment:<id>`, `review-comment:<id>`, `review:<id>`.
    - A non-zero exit raises `GitHubError` with stderr.
  - `PrMergeRequested(task_id: int, repo: str, pr_number: int, touches_platform: bool, touches_core: bool, summary: str, findings: list[str])`. `gate()` returns `"merge_platform_pr"` if `touches_platform`, otherwise `"merge_pr"`.
  - Facts: `PrMerged(task_id, pr_number)`, `PrMergeFailed(task_id, pr_number, error: str)`.
  - `touches(repo: str, core_repo: str, files: list[str]) -> tuple[bool, bool]`: returns `(False, False)` unless `repo == core_repo`; otherwise `(any under "platform/", any under "platform/" or "apps/")`.
  - `core.tools.github.register(router, tool: GitHubTool, merge_method: str) -> None`. Merge handler: `tool.pr_merge` succeeds → `PrMerged` plus `TaskCompleted(touched_core=req.touches_core)`; a `GitHubError` → `PrMergeFailed`. Also registers the projector that resets `validate_failures` on `PrMergeRequested`.
  - **Fake** `tests/fakes/github_state.py`, class `FakeGitHub(root: Path)`. State lives in `root/state.json`, and the bare repos at `root/remotes/<owner>/<name>.git`. Methods:
    - `create_repo(repo, files: dict[str, str]) -> None`: bare repo plus an initial commit on `main`.
    - `remote_template -> str`: `"file://<root>/remotes/{repo}.git"`.
    - `bin_dir -> Path`: the directory holding the fake `gh`.
    - `env() -> dict[str, str]`: `PATH` with `bin_dir` first, and `FAKE_GH_ROOT`.
    - `add_comment(repo, number, author, body, kind="pr_comment") -> None`
    - `merge_on_github(repo, number, by) -> None`
    - `close_on_github(repo, number) -> None`
    - `pr(repo, number) -> dict[str, object]`
  - **Fixture `fake_github`** (root `conftest.py`): a `FakeGitHub` under `tmp_path`. It sets `FAKE_GH_ROOT` and the `PATH` prefix in `os.environ` via `monkeypatch`, and offers `.tool(runtime_dir) -> GhCli` built with `gh_bin=str(bin_dir / "gh")` and `remote_template`.
  - **The fake `gh` script** supports only the invocations above, plus `pr create --title T --body B [--base main]`. With no `-R`, the repo comes from the cwd's `origin` URL, and the head is the current branch. `pr merge` really squash-merges into the base in the bare repo and deletes the branch. `pr view --json files` is computed with `git diff --name-only base...head`.

- [ ] **Step 1: Write failing tests.**

```python
def test_worktree_create_and_reuse(tmp_path, fake_github): ...  # ensure_worktree twice; same path; branch checked out
def test_pr_roundtrip(tmp_path, fake_github):
    # in a worktree: commit, push, run fake gh "pr create"; GhCli.pr_view → state "open", head_ref == branch
    # pr_files == ["x.txt"]; pr_merge → pr_view state "merged"; origin/main contains x.txt
def test_comments_external_ids(tmp_path, fake_github): ...  # add_comment → pr_comments()[0].external_id startswith "issue-comment:"
def test_gh_failure_raises(tmp_path, fake_github): ...  # pr_view of missing PR → GitHubError
def test_merge_gate_selection():
    assert PrMergeRequested(..., touches_platform=True, ...).gate() == "merge_platform_pr"
def test_merge_handler_success_and_failure(engine, router, fake_github): ...  # PrMerged+TaskCompleted / PrMergeFailed
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(tools.github): gh Tool, fake GitHub, merge handler`.

---

### Task 7: sources — items, originators, GitHub reader, sweeps

**Files:**
- Create: `platform/core/sources/__init__.py`, `models.py`, `facts.py`, `trust.py`, `sweep.py`, `schedule.py`, `register.py`, `readers/__init__.py`, `readers/github.py`.
- Create: migration `0005_sources.py`.
- Modify: `schema.py`.
- Test: `platform/tests/sources/test_reader.py`, `test_sweep.py`, `test_trust.py`, `test_schedule.py`.

**Interfaces:**
- Consumes: `GitHubTool`, `RemoteComment`, `PrState`, `TaskRow` / `ProjectRow`, Router, `append`.
- Produces:
  - `TrustLevel = Literal["internal", "trusted", "unknown"]`.
  - `ItemRow` (table `items`) and `OriginatorRow` (table `originators`), per the design.
  - Requests: `SweepRequested()`, `ItemsMarkHandledRequested(item_ids: list[int])`.
  - Facts:
    - `ItemArrived(item_id, channel, kind, external_id, project_id, task_id, originator, verified: bool, trust_level, body, url, path: str | None, line: int | None, handled: bool)`
    - `ItemsHandled(item_ids: list[int])`
  - `readers.github.RawItem` (dataclass): `external_id`, `kind`, `originator`, `verified`, `body`, `url`, `path`, `line`.
  - `readers.github.read_pr(tool, repo, number) -> list[RawItem]`: comments as-is (`verified=True`), plus a state item when merged (`pr:<n>:merged`, originator `merged_by`) or closed (`pr:<n>:closed`). Readers never assign trust.
  - `sources.trust_level(db, channel, originator, verified) -> TrustLevel`: unverified → `unknown`; listed → its level; otherwise `unknown`.
  - `sources.seed_owner(db, login: str) -> None`: stores `("github", login, "internal")` if absent.
  - `sources.SELF_ECHO_MARKER = "<!-- robot-agent -->"`.
  - `sources.open_pr_tasks(db) -> list[TaskRow]`: Tasks that have a `pr_number` and state `active` or `blocked`.
  - `sources.sweep(db, tool) -> int`: for each open-PR Task, reads and skips known `external_id`s. Each new item is inserted with its trust level and an `ItemArrived` appended. `handled=True` if the body contains the marker. Returns the count.
  - `SweepSchedule(engine, bus, router, minutes: int)`:
    - `async run()`: every `minutes`, if `open_pr_tasks` is non-empty, submits `SweepRequested` as `core:sources`.
    - `tick(db) -> bool`: one evaluation; used by tests.
  - `core.sources.register(router, tool) -> None`.

- [ ] **Step 1: Write failing tests.**

```python
def test_reader_merged_state_item(fake_github): ...  # merged → RawItem kind "pr_merged", originator == merger
def test_trust_owner_internal_unknown_otherwise(engine): ...
def test_sweep_creates_items_with_trust(engine, router, fake_github): ...
def test_sweep_dedupes_items(engine, router, fake_github): ...  # sweep twice → second returns 0; one ItemArrived per comment
def test_self_echo_marked_handled(engine, router, fake_github): ...
def test_schedule_skips_without_open_prs(engine, router): ...  # tick → False, no SweepRequested fact
def test_schedule_sweeps_with_open_pr(engine, router, fake_github): ...  # tick → True, SweepRequested principal "core:sources"
def test_mark_handled(engine, router): ...
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(sources): GitHub channel, items, originators, sweeps`.

---

### Task 8: registry, Development manifest, services and wiring

**Files:**
- Create: `platform/core/registry/__init__.py`, `manifest.py`, `models.py`, `loader.py`.
- Create: migration `0006_registry.py`.
- Create: `platform/core/services.py`, `platform/core/wiring.py`.
- Create: `apps/development/manifest.yaml` (exactly as in the design § Manifest).
- Modify: `schema.py`.
- Test: `platform/tests/registry/test_manifest.py`, `platform/tests/test_wiring.py`.

**Interfaces:**
- Consumes: Tasks 2–7.
- Produces:
  - `TaskTypeSpec`: `steps: list[StepKind]`, `deliverable: str`, `verification_cost: Literal["low", "medium", "high"]`, `on_failure: Literal["retry_once_then_block"]`.
  - `Manifest`: `name`, `subject`, `manager: str` (`"module:Class"`), `project_steps: list[Literal["plan"]]`, `task_types: dict[str, TaskTypeSpec]`, `gates: list[str]`, `policy_defaults: dict[str, Level]`, `capabilities: Capabilities` (`consumed.tools`, `consumed.channels`). A validator requires `set(policy_defaults) == set(gates)`, and requires both `build` and `cleanup` task types.
  - `AppRow` (table `apps`): `name`, `lifecycle`, `manifest_hash`.
  - `load_manifests(apps_dir: Path) -> list[Manifest]`.
  - `install(db, manifest) -> None`: on first install, inserts an `AppRow` and calls `policy.seed`; otherwise updates only the hash.
  - `import_object(path: str) -> object`.
  - `core.services.Services` (dataclass): `config: Config`, `engine: Engine`, `bus: Bus`, `router: Router`, `github: GitHubTool`.
  - `core.wiring.build_services(config: Config, github: GitHubTool | None = None) -> Services`:
    1. Creates `runtime_dir` subdirectories (`artifacts/sessions`, `repos`, `worktrees`), runs `migrate`, makes the engine, Bus, `Policy` and `Router`. `github` defaults to `GhCli`.
    2. Registers components: `inbox.register(router, config.repos, work.project_is_active)`, `work.register(router, github)`, `tools.github.register(router, github, config.merge_method)`, `sources.register(router, github)`, and the route's own `RequestWithdrawRequested` handler. `CoreRestartRequested` is a stub here that raises `NotImplementedError`; Task 12 replaces it.
    3. Installs manifests and seeds the owner originator.
  - `Services.transaction() -> ContextManager[Session]`: `core.db.transaction(engine, bus)`.

- [ ] **Step 1: Write failing tests.**

```python
def test_development_manifest_valid(): m = load_manifests(REPO/"apps")[0]; assert m.gates == ["change_project_plan","accept_task_plan","merge_pr","merge_platform_pr"]
def test_install_seeds_once(engine): ...  # install, change level, install again → unchanged
def test_every_request_type_has_handler(tmp_path, fake_github):
    s = build_services(cfg(tmp_path, fake_github), github=GhCli(...)); s.router.assert_complete()
def test_platform_gate_pinned_after_install(...): ...  # AutonomyRow(merge_platform_pr).pinned is True
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(registry): manifests, Development manifest, wiring`.

---

### Task 9: Session runner, pi harness, fake pi

**Files:**
- Create: `platform/core/work/sessions/runner.py`, `app.py`, `harness/__init__.py`, `harness/pi.py`.
- Create: `platform/tests/fakes/fake_pi.py`.
- Test: `platform/tests/sessions/test_harness.py`, `test_runner.py`.

**Interfaces:**
- Consumes: `Services`, `StepRow` / `TaskRow` / `ProjectRow`, the step/session Facts, `GitHubTool.ensure_clone/fetch/ensure_worktree/pr_view`.
- Produces:
  - `SessionSpec` (dataclass): `prompt: str`, `system_prompt_files: list[Path]`, `cwd: Path`, `env: dict[str, str]`, `name: str`.
  - `HarnessResult` (dataclass): `settled: bool`, `aborted: bool`, `timed_out: bool`, `exit_code: int | None`, `tokens: int | None`, `cost_usd: float | None`, `error: str | None`.
  - **`run_pi(spec, artifacts_dir: Path, timeout_s: float, pi_command: list[str], pi_args: list[str]) -> HarnessResult`** (async).
    - Launches `[*pi_command, "--mode", "rpc", "--session-dir", artifacts/"pi", "--name", spec.name, "--approve", *("--append-system-prompt", f) for each file, *pi_args]` with `cwd=spec.cwd` and `env = os.environ | spec.env`.
    - Writes `{"id": "p1", "type": "prompt", "message": spec.prompt}`.
    - Reads stdout as bytes and splits only on `b"\n"`, stripping a trailing `\r`. Every record is appended to `artifacts/events.jsonl`.
    - Answers an `extension_ui_request` with `{"type": "extension_ui_response", "id": <its id>, "cancelled": true}`.
    - On `agent_settled`: sends `{"id": "s1", "type": "get_session_stats"}` and reads `data.tokens.total` and `data.cost`; closes stdin, waits 30s, then SIGTERM.
    - On timeout: sends `{"type": "abort"}`, closes stdin, waits 30s, then SIGTERM; `timed_out=True`.
    - Stderr goes to `artifacts/stderr.log`.
  - **`SessionApp`** (Protocol, `work/sessions/app.py`):
    - `spec(db, step: StepRow, workdir: Path, outcome_path: Path) -> SessionSpec`
    - `parse_outcome(db: Session, step: StepRow, data: object) -> BaseOutcome`: raises `OutcomeInvalid`. Any app-level validity check belongs here, so an invalid outcome always takes the ordinary `StepFailed` path.
  - **`BaseOutcome(BaseModel)`**: `status: Literal["done", "needs_input", "failed"]`, `summary: str`, `question: str | None = None`, `error: str | None = None`, `pr_number: int | None = None`.
  - **`SessionRunner(services: Services, apps: dict[str, SessionApp])`.**
    - **`startable(db) -> list[StepRow]`:** pending Steps by ascending id. It skips any Project that already has an `active` Step, never has more than `config.max_sessions` active overall, and skips Projects that aren't `active`.
    - **`async run()`:** on each bus wake, for each startable Step:
      1. Prepares the workdir. A Task Step uses `<runtime>/worktrees/<task_id>` (`ensure_worktree(repo, path, task.branch, base)`); a Project Step uses `worktrees/project-<id>` (`branch=None`).
      2. Appends `SessionStarted` and `StepActivated`, and commits.
      3. Runs the harness in a task (`env` adds `DEV_OUTCOME_PATH`, `DEV_TASK_ID`, `DEV_STEP_ID`, `DEV_STEP_KIND`, `DEV_SESSION_ID`).
    - **`finish(db, step, session_id, result: HarnessResult, outcome_path: Path) -> None`.** In one transaction:
      - If the Session settled and the outcome parses: append `SessionEnded`.
      - **`status == "failed"`:** `StepFailed(error)`.
      - **`pr_number` set:** for a Task Step, verify with `pr_view`. The PR must be `open` with `head_ref == task.branch`; otherwise `StepFailed("PR #n not found on branch …")`. If the PR is new, append `TaskPrRecorded`.
      - **Otherwise:** `StepDone(result=outcome.model_dump())`.
      - **Failed Session** (no outcome, invalid outcome, timeout, not settled): `SessionFailed` plus `StepFailed(error)`.
    - **`recover(db) -> None`** (startup): each `running` Session gets `SessionInterrupted`, and its Step `StepInterrupted`.
  - **Fake pi** (`fake_pi.py`):
    - Speaks the RPC subset above.
    - Scenario: env `FAKE_PI_SCENARIO` points to JSON `{"<kind-key>": [entry, …]}`, where the kind key is `project-plan`, `plan`, `execute` or `validate`. Entries are consumed in order via the counter file `<scenario>.state`.
    - Entry: `{"behaviour": "normal"|"crash"|"hang"|"no_outcome"|"bad_json", "edits": {"path": "content"}, "commit": bool, "push": bool, "open_pr": bool, "comment": str|null, "outcome": {...}, "emit": [raw lines]}`.
    - `open_pr` runs `gh pr create` from `PATH` (the fake gh). The outcome may use the placeholder `"$PR"` (replaced with the created PR number) and `"$SHA"` (HEAD).
    - `emit` lets tests send hostile records (e.g. a string containing U+2028).

- [ ] **Step 1: Write failing tests.**

```python
async def test_harness_normal_session(tmp_path): ...  # settled, tokens/cost from stats, events.jsonl has records
async def test_framing_unicode_separator(tmp_path): ...  # emit '{"type":"message_update","x":"a\u2028b"}' then settle → settled
async def test_exit_without_settled_fails_step(tmp_path, runner_env): ...  # behaviour crash → StepFailed, SessionFailed
async def test_timeout_aborts(tmp_path): ...  # behaviour hang, timeout 1s → timed_out
async def test_extension_ui_cancelled(tmp_path): ...
def test_invalid_outcome_fails_step(runner_env): ...
def test_pr_number_verified_and_recorded(runner_env, fake_github): ...  # TaskPrRecorded; wrong branch → StepFailed
def test_runner_respects_limits(runner_env):
    # 3 projects, 1 pending Step each + a 2nd pending Step in project A; max_sessions=2
    # startable() → [A1, B1]; after A1 active: startable() excludes A2
def test_recover_marks_interrupted(runner_env): ...
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(work.sessions): pi RPC harness, Session runner, fake pi`.

---

### Task 10: Development Sessions — outcomes, context, prompts

**Files:**
- Create: `apps/development/development/outcomes.py`, `steps.py`, `context.py`.
- Create: `apps/development/development/prompts/common.md`, `project-plan.md`, `plan.md`, `execute.md`, `validate.md`, `cleanup.md`.
- Test: `apps/development/tests/test_outcomes.py`, `test_context.py`.

**Interfaces:**
- Consumes: `BaseOutcome`, `OutcomeInvalid`, `SessionApp`, `SessionSpec`, `PlanChange`, the rows.
- Produces:
  - Outcomes:
    - `ProjectPlanOutcome(BaseOutcome)`: `plan_change: PlanChange | None`, required when `status == "done"`.
    - `TaskPlanOutcome`: `commit_sha: str | None`, `section_md: str | None` (both required when done).
    - `ExecuteOutcome`: `pr_number` required when done.
    - `ValidateOutcome`: `verdict: Literal["pass", "fail"] | None`, `findings: list[str] = []` (verdict required when done).
  - `outcome_model(step: StepRow, task_type: str | None) -> type[BaseOutcome]`.
  - `StepInput(BaseModel)`: `feedback: str | None`, `comments: list[CommentRef]` (`item_id`, `author`, `body`, `url`, `path`, `line`), `findings: list[str]`, `owner_text: str | None`, `qa: list[QA]` (`question`, `answer`), `merge_error: str | None`, `guidance: str | None`, `owner_asked: bool = False`, `breakdown: bool = False`. Has `to_json() -> dict[str, JsonValue]` and `from_json(d) -> StepInput`.
  - `DevelopmentSessions(SessionApp)`:
    - `spec` builds the prompt with `render_context(...)` and picks the system prompt files `[common.md, <kind file>]`. The kind file is `project-plan.md` for a Project Step, `plan.md` for a Task plan Step, `cleanup.md` for an execute Step on a cleanup Task, and otherwise `<kind>.md`. Name: `"<project-slug>/<task-position or 'project'>/<kind>-<step_id>"`.
    - `parse_outcome(db, step, data)` validates with `outcome_model`. For a Project plan Step it also runs `plan_change_errors(db, step.project_id, change)`. Either failing raises `OutcomeInvalid` with the error text, so an invalid plan change is an ordinary Step failure (retried once, then a Decide Note).
  - `render_context(project: ProjectRow, tasks: list[TaskRow], task: TaskRow | None, step: StepRow, inp: StepInput, design_doc: str) -> str`: markdown with headed sections in this order: Project goal; Tasks (position, title, state; this Task marked); This Task (title, description, branch, PR); Step (kind, id); Design doc (path and this Task's section heading `## Task <position>: <title>`); Input (only the non-empty fields); Outcome contract (the outcome JSON shape for this kind, and the `$DEV_OUTCOME_PATH` instruction).
- **Prompt content** (wording is the builder's; these rules must appear):
  - **`common.md`:** the rules from design § Common rules for every Session, and the outcome protocol. On ending, the agent writes JSON to `$DEV_OUTCOME_PATH` as its last act. If a GitHub comment is ever unavoidable, it must include the self-echo marker. Plus "you are unattended".
  - **`project-plan.md`:**
    - Propose the plan change only; the cleanup Task is already present.
    - Size Tasks as one PR each.
    - Ops touch only Ready Tasks.
    - `breakdown: true` means this is the first plan, so propose title and goal.
    - `owner_text` is the owner's steer.
    - An empty ops list is valid.
  - **`plan.md`:**
    - Write or replace the section `## Task <position>: <title>` (subsections `### Plan`, `### Design`) in `docs/projects/<slug>/design.md`.
    - Commit and push the branch; report `commit_sha` and `section_md`.
    - No code changes.
  - **`execute.md`:**
    - Implement the accepted section and update it to match what was built.
    - Run the repo's check (`platform/check` in this repo) until it passes.
    - Commit, push, and open the PR with `gh pr create --base <base>` if there's none.
    - Address every input item.
    - Report `pr_number`.
  - **`validate.md`:**
    - Review `gh pr diff` against the section; run the check.
    - Never push.
    - Report the verdict and concrete must-fix findings.
  - **`cleanup.md`:** move what must last into code or long-lived docs, delete `docs/projects/<slug>/`, check, PR.

- [ ] **Step 1: Write failing tests.**

```python
def test_execute_done_requires_pr_number(): ...  # OutcomeInvalid
def test_validate_done_requires_verdict(): ...
def test_project_plan_outcome_parses_ops(): ...  # create/edit/move/abandon round-trip into PlanChange
def test_invalid_plan_change_is_invalid_outcome(engine): ...  # op on an active Task → OutcomeInvalid naming the Task
def test_prompt_file_choice(): ...  # project plan → project-plan.md; cleanup execute → cleanup.md
def test_context_includes_only_nonempty_input(): ...  # feedback present → "## Input" contains it; no "merge_error"
def test_context_names_design_section(): ...  # "## Task 2: Session console" and "docs/projects/attended/design.md"
```

- [ ] **Step 2: Run** `uv run pytest apps/development -q` and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(development): Session outcomes, context, prompts`.

---

### Task 11: the Development Manager

**Files:**
- Create: `apps/development/development/manager/__init__.py` (exports `Manager`), `manager.py`, `notes.py`, `plan_render.py`, `schedule.py`, `projects.py`, `tasks.py`, `github.py`, `failures.py`.
- Test: `apps/development/tests/manager/conftest.py` (fixture `dev`: services from `build_services` with the fake GitHub, plus a `Manager` and a `drive()` helper that calls `SubscriberRunner.catch_up(manager)` until quiet, plus helpers `finish_step(step_id, outcome)` and `fail_step(step_id)` that append `StepDone` / `StepFailed` as `core:work`), and `test_projects.py`, `test_tasks.py`, `test_github.py`, `test_failures.py`.

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `Manager(services: Services, manifest: Manifest)`. It implements `Subscriber`, with `name = "manager:development"` and principal `manager:development` on every Request it submits.
  - `handle(db, fact)` dispatches by Fact type to the reaction functions below, then calls `pump(db, project_id)` for the Fact's Project.
  - Helpers on `Manager`:
    - `submit(db, request, *, project_id=None, task_id=None, step_id=None) -> str`
    - `start_step(db, kind: StepKind, project_id: int, task_id: int | None, inp: StepInput) -> None`
    - `note(db, req: NoteRaiseRequested) -> None`
  - Standard responses in `notes.py`: `APPROVE`, `APPROVE_MERGE` (id `approve`, label "Approve & merge"), `REQUEST_CHANGES` (text), `DECLINE`, `ABANDON_PROJECT`, `ABANDON_TASK`, `ANSWER` (text), `RETRY`, `GUIDANCE` (text), `RESTART_NOW` (id `restart_now`), `LATER`, `ACKNOWLEDGE`.
  - Note builders, one per row of design § Notes, each returning a `NoteRaiseRequested` with that row's kind and responses: `project_plan_note`, `task_plan_note`, `pr_note`, `steer_note`, `failure_note`, `restart_note`, `info_note`.
  - `render_plan_change(tasks: list[TaskRow], change: PlanChange) -> str`: a markdown list of the resulting order. Marks are `+` for new, `~` for edited, `↕` for moved, and a struck-through line for abandoned. A title/goal revision is shown first.
  - `schedule.project_busy(db, project_id) -> bool`: true if any Step of the Project is `pending` or `active`, any Project Step is `held`, or any Task is `active` or `blocked`.
  - `schedule.next_task(db, project_id) -> TaskRow | None`: the `ready` Task with the lowest position.
  - **`pump`:** if the Project is `active` and not busy and `next_task` exists, start that Task's first Step kind from `manifest.task_types[task_type].steps[0]`.

**Reactions** (each must have a test of the same name in brackets):

- **`NoteRaised` by owner** (`projects.py`):
  - With `target_repo`: `ProjectCreateRequested` (title = first line ≤ 80 chars, goal = full text, `slug = slugify(title)` made unique with a `-2`, `-3`… suffix, `base_branch="main"`). Then a Project plan Step with `StepInput(owner_text=text, breakdown=True)`. Then `NoteClearRequested(link="#/projects/<id>")`. [`test_owner_note_creates_project_and_plan_step`]
  - With `target_project_id`: a Project plan Step with `owner_text` and `owner_asked=True`, then clear with a link. [`test_owner_note_about_project_starts_plan_step`]
- **`StepDone`, Project plan Step:**
  - `needs_input` → Steer Note. [`test_project_plan_needs_input_steer`]
  - Empty `plan_change` → nothing, plus an Info Note "No plan change" only if `owner_asked`. [`test_empty_plan_change_info_only_if_asked`]
  - Otherwise `ProjectPlanChangeRequested(breakdown=inp.breakdown)`. Invalid plan changes never get here; they fail in `parse_outcome` (Task 10). [`test_plan_change_requested_and_held`]
- **Gated Requests** are always submitted with the `step_id` of the Step whose result they carry, so the Step projects to `held`.
- **`RequestHeld`:** raise the gate's Review Note (Project plan / Task plan / PR). For a Task gate, also `TaskBlockRequested(owner, "awaiting approval: <gate>")`. [`test_held_gate_raises_review_and_blocks_task`]
- **`RequestAllowed` with level `act_and_report`:** Info Note. [`test_act_and_report_info_note`]
- **`RequestApproved` for a Task gate:** `TaskUnblockRequested` **only if the Task is still `blocked`**. After an approved merge, the Task is already `done` by the time the Manager reads it. The follow-up comes from the result Fact. [`test_approve_unblocks`, `test_approved_merge_does_not_unblock_done_task`]
- **`ProjectPlanChanged`:** nothing beyond `pump`. [covered by `test_approved_breakdown_starts_first_task`]
- **`RequestDeclined`:**
  - `request_changes` → unblock and start another Step of the held Step's kind, with `feedback=text`. [`test_request_changes_reruns_step_with_feedback`]
  - `decline` (Project plan) → nothing. [`test_decline_plan_keeps_plan`]
  - `abandon_task` → `TaskAbandonRequested`. [`test_abandon_task_response`]
  - `abandon_project` → `ProjectAbandonRequested`. [`test_abandon_project_response`]
- **`StepDone`, Task plan Step:** `TaskPlanAcceptRequested(commit_sha, section_md, summary)`. [`test_task_plan_requests_accept`]
- **`TaskPlanAccepted`:** start an execute Step. [`test_accepted_plan_starts_execute`]
- **`StepDone`, execute:** start validate. [`test_execute_then_validate`]
- **`StepDone`, validate:**
  - `fail` and `validate_failures < validate_max_rounds` → execute with `findings`. [`test_validate_fail_reruns_execute`]
  - `pass`, or rounds exhausted:
    1. If unhandled comment items exist for the Task, start execute with them and submit `ItemsMarkHandledRequested`.
    2. Otherwise compute `touches(repo, config.core_repo, tool.pr_files(...))` and submit `PrMergeRequested` with the findings.

    [`test_validate_pass_requests_merge`, `test_rounds_exhausted_requests_merge_with_findings`, `test_unhandled_comments_before_merge`]
- **`PrMergeRequested` touching `platform/`:** uses the `merge_platform_pr` gate. [`test_platform_pr_uses_platform_gate`]
- **`TaskCompleted`:**
  - Info Note "Merged: <title>".
  - If `touched_core` → restart Decide Note.
  - If the Task is the cleanup Task → `ProjectCompleteRequested` plus an Info Note "Project complete".
  - Else, if any `ready` Task remains → Project plan Step.

  [`test_completed_info_restart_and_replan`, `test_cleanup_completes_project`]
- **`PrMergeFailed`:** unblock (if blocked), then execute with `merge_error`. [`test_merge_failure_reruns_execute`]
- **`ItemArrived`, comment kinds, unhandled, Task not done** (`github.py`):
  1. If the Task has a held `PrMergeRequested`: `RequestWithdrawRequested` and `NoteClearRequested(reason="PR comments arrived")`, then unblock.
  2. If the Project has no `pending`/`active` Step: start execute with all unhandled comment items for the Task, then mark them handled.

  [`test_comment_clears_review_and_reruns_execute`, `test_comment_during_session_waits`]
- **`ItemArrived` `pr_merged`:**
  - If the Task is not done: withdraw and clear any held merge Request, then `TaskCompleteRequested(touched_core from touches(repo, config.core_repo, pr_files))`. [`test_merged_on_github_completes_task`]
  - If the Task is done: nothing. [`test_merged_item_after_core_merge_ignored`]
- **`ItemArrived` `pr_closed`:** if the Task is not done/abandoned → `TaskAbandonRequested("PR closed on GitHub")`. [`test_closed_on_github_abandons`]
- **`TaskAbandoned`:**
  - Clear the Task's open Notes and withdraw its held Requests.
  - If `by != "owner"` → Info Note.
  - If `ready` Tasks remain → Project plan Step.

  [`test_abandoned_task_replans`]
- **`ProjectAbandoned`:** clear all of the Project's open Notes and withdraw its held Requests. [`test_project_abandoned_clears_notes`]
- **`StepDone` with `needs_input` on a Task Step** (`failures.py`): Block on owner, plus a Steer Note with `provenance["step_id"]`. On `NoteAnswered` `answer` → unblock and start another Step of the same kind with `qa` appended. A Project plan Step works the same way, without blocking anything. [`test_needs_input_steer_and_answer`, `test_project_plan_needs_input_answer`]
- **`StepFailed`:**
  - `consecutive_failures == 1` → another Step of the same kind with the same input.
  - `>= 2` → Block on owner plus a Decide Note (Retry · Abandon task · Reply with guidance). For a Project Step: Retry · Abandon project · Reply with guidance, with no block.
  - On answer: `retry` → same input; `guidance` → input with `guidance=text`; abandon → abandon.

  [`test_failure_retry_then_decide`, `test_decide_guidance_reruns`]
- **`StepInterrupted`:** another Step of the same kind with the same input; doesn't count as a failure. [`test_interrupted_restarts`]
- **Scheduling:** [`test_one_session_per_project`, `test_plan_step_runs_while_task_held`, `test_next_task_waits_for_held_project_plan`]

- [ ] **Step 1: Write the failing tests** named above. Each drives Facts through `dev`. Example:

```python
def test_comment_clears_review_and_reruns_execute(dev):
    t = dev.task_at_merge_gate()                       # helper: walks a Task to a held PrMergeRequested
    note = dev.open_note(task_id=t.id, kind="review")
    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    dev.sweep(); dev.drive()
    assert dev.note(note.id).state == "cleared"
    assert dev.request(note.request_id).state == "withdrawn"
    step = dev.latest_step(t.id); assert step.kind == "execute" and step.state == "pending"
    assert StepInput.from_json(step.input).comments[0].body == "rename foo"
```

- [ ] **Step 2: Run** `uv run pytest apps/development/tests/manager -q` and expect FAIL.
- [ ] **Step 3: Implement** module by module, running that module's tests as you go.
- [ ] **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(development): Manager — decide and delegate`.

---

### Task 12: client, notifier, main

**Files:**
- Create: `platform/core/client/__init__.py`, `app.py`, `schemas.py`, `queries.py`, `session_log.py`, `restart.py`, `openapi.py`.
- Create: `platform/core/notifier/__init__.py`, `hub.py`.
- Create: `platform/core/__main__.py`.
- Modify: `platform/core/wiring.py`: add `Core` and `run_core`, and register the real `CoreRestartRequested` handler.
- Test: `platform/tests/client/test_api.py`, `test_session_log.py`, `platform/tests/test_main.py`.

**Interfaces:**
- Consumes: `Services`, `build_services`, `Manager`, `DevelopmentSessions`, `SessionRunner`, `SweepSchedule`, `SubscriberRunner`.
- Produces:
  - `core.wiring.Core` (dataclass): `services`, `subscribers: SubscriberRunner`, `sessions: SessionRunner`, `sweeps: SweepSchedule`, `notifier: Notifier`, `app: FastAPI`.
  - `core.wiring.build_core(config, github: GitHubTool | None = None) -> Core`: imports each manifest's `manager` with `import_object(...)(services, manifest)`, and builds `SessionRunner(services, {"development": DevelopmentSessions()})`.
  - `async run_core(core: Core) -> None`: calls `sessions.recover`, then runs the subscribers, sessions, sweeps, notifier and `uvicorn.Server(port=config.port, host="127.0.0.1")` together.
  - **`create_app(services, notifier) -> FastAPI`.** Every command endpoint is `async def` and opens `services.transaction()`.

    | Method & path | Body / query | Request (principal `owner`) | Errors |
    |---|---|---|---|
    | `GET /api/config` | — | — (returns `{repos}`) | |
    | `GET /api/notes` | `state=open\|all` | — | |
    | `GET /api/notes/{id}` | — | — | 404 |
    | `POST /api/notes` | `{text, repo?, project_id?}` | `NoteRaiseRequested(kind=None, title=first line, body_md=text, target_…)` | `InvalidOwnerNote` → 400 |
    | `POST /api/notes/{id}/answer` | `{response, text?}` | `NoteAnswerRequested`; when `response == "restart_now"`, also `CoreRestartRequested` | `NoteNotOpen` → 409, `InvalidNoteResponse` → 400 |
    | `GET /api/projects`, `GET /api/projects/{id}` | — | — | |
    | `POST /api/projects/{id}/abandon` | `{reason?}` | `ProjectAbandonRequested` | |
    | `GET /api/tasks` | `state?` | — | |
    | `GET /api/tasks/{id}` | — | — (Task + Steps + Sessions + Requests + items + Notes + Facts) | |
    | `POST /api/tasks/{id}/abandon` | `{reason?}` | `TaskAbandonRequested` | |
    | `GET /api/sessions/{id}/log` | — | — (`list[SessionLogEntry]`) | |
    | `POST /api/sources/github/sweep` | — | `SweepRequested` | |
    | `POST /api/core/restart` | — | `CoreRestartRequested` | |
    | `WS /api/ws` | — | — | |
    | `GET /` and static files | — | serves `platform/ui/dist` if present | |

  - `schemas.py`: Pydantic response models `NoteOut`, `ProjectOut`, `ProjectDetailOut`, `TaskOut`, `TaskDetailOut`, `StepOut`, `SessionOut`, `RequestOut`, `ItemOut`, `FactOut`, `SessionLogEntry(kind: Literal["text", "tool_call", "tool_result", "error"], text: str, tool: str | None)`.
  - `session_log.condense(events_path: Path) -> list[SessionLogEntry]`: assistant text from `message_end`, tool calls from `tool_execution_start` (`toolName` + `args` JSON, truncated to 500 chars), tool results from `tool_execution_end` (truncated to 2000 chars; `error` kind if `isError`).
  - `restart.perform(checkout_dir: Path) -> None`: runs `git pull --ff-only`, `uv sync`, `npm ci && npm run build` in `platform/ui`, then schedules `os._exit(75)` after 0.5s. The `CoreRestartRequested` handler calls it.
  - `Notifier(engine, bus)`: `async run()` keeps an in-memory last id (starting at the max Fact id), and on each wake broadcasts `{"fact_type", "fact_id", "project_id", "task_id", "note_id"}` (`note_id` from the payload when present) to every connected WebSocket.
  - `openapi.py`: `python -m core.client.openapi` prints the schema JSON.
  - `__main__.py`: `load_config()`, then `build_core`, then `asyncio.run(run_core(core))`.

- [ ] **Step 1: Write failing tests** with `httpx.AsyncClient` over `create_app`, with the fake GitHub:

```python
async def test_raise_note_new_project(api): r = await api.post("/api/notes", json={"text":"Project: x","repo":"robbie-sp/robot"}); assert r.status_code == 200
async def test_raise_note_bad_repo_400(api): ...
async def test_answer_cleared_note_409(api, dev_state): ...
async def test_answer_restart_now_submits_restart(api, monkeypatch): ...  # restart.perform patched; called once
async def test_task_detail_includes_steps_and_facts(api, dev_state): ...
async def test_ws_receives_fact(api): ...  # connect, raise note, receive message with fact_type "NoteRaised"
def test_condense_session_log(tmp_path): ...  # fixture events.jsonl → [text, tool_call, tool_result]
def test_build_core_wires_manager(tmp_path, fake_github): ...  # build_core(...).subscribers has "manager:development"
```

- [ ] **Step 2: Run** and expect FAIL. **Step 3: Implement.** **Step 4: Run** `platform/check` and expect PASS.
- [ ] **Step 5: Commit** `feat(client): HTTP API, WebSocket notifier, Core entrypoint`.

---

### Task 13: UI

**Files:**
- Create in `platform/ui/`: `package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`.
- Create in `platform/ui/src/`: `main.tsx`, `App.tsx`, `api.ts` (generated), `client.ts`, `notify.ts`, `styles.css`, `pages/Inbox.tsx`, `pages/Projects.tsx`, `pages/Tasks.tsx`, `pages/Task.tsx`, `components/NoteDetail.tsx`, `components/RaiseNote.tsx`, `components/SessionLog.tsx`, `components/Pill.tsx`, `lib/group.ts`.
- Create: `platform/ui/scripts/gen-api.sh`.
- Test: `platform/ui/src/lib/group.test.ts`, `platform/ui/src/notify.test.ts`.

**Interfaces:**
- Consumes: the Task 12 API, and the OpenAPI schema via `uv run python -m core.client.openapi`.
- Produces:
  - **`package.json` scripts:**
    - `dev` (vite, proxying `/api` with `ws: true` to `127.0.0.1:8765`)
    - `build`
    - `gen-api` (`scripts/gen-api.sh`: dumps the schema and runs `openapi-typescript` → `src/api.ts`)
    - `check`: `npm run gen-api -- --check && tsc --noEmit && vitest run && vite build`. `--check` regenerates to a temp file and fails if it differs from `src/api.ts`.
  - **`lib/group.ts`:** `groupNotes(notes: NoteOut[]): {needsYou: NoteOut[]; forInformation: NoteOut[]}`. *Needs you* = kind `review`, `steer` or `decide`; *For information* = `info`. Both newest first. Owner-raised Notes are excluded.
  - **`notify.ts`:** `shouldNotify(prev: Set<number>, next: NoteOut[], hidden: boolean): NoteOut[]` returns new open Notes when `hidden` is true. `useNotifications()` asks permission on first load and shows `new Notification("<Kind>: <title>")`; clicking focuses the window and goes to `#/inbox/<id>`.
  - **`client.ts`:** `api<T>(path, init?)` and `useLiveQuery<T>(path)`, which refetches on every WebSocket message (reconnecting with 2s backoff).
  - **Screens:** per design § Client (Rail, Inbox, Projects, Task, Raise note).
    - Hash routes: `#/inbox`, `#/inbox/:id`, `#/projects`, `#/projects/:id`, `#/tasks`, `#/tasks/:id`.
    - Response buttons are rendered from `note.responses`. A `takes_text` response opens an inline textarea and submit. Errors (409) show inline: "This note was cleared".
  - **Style** (`styles.css`): CSS variables taken from `design/desktop-ui.html`: `--bg: #fbf6f1`, `--accent: #b5573b`, DM Sans (system fallback, no web font fetch), pane radius 8–10px. Pills: Decide blue, Review, Steer, Info, Blocked red. Copy the kind pill colours from that file.

- [ ] **Step 1: Write failing vitest tests.**

```ts
test("groupNotes splits and orders", () => { const g = groupNotes([n(1,"info"), n(2,"review"), n(3,"decide")]);
  expect(g.needsYou.map(x=>x.id)).toEqual([3,2]); expect(g.forInformation.map(x=>x.id)).toEqual([1]); });
test("groupNotes excludes owner notes", ...);
test("shouldNotify only new open notes when hidden", ...);
```

- [ ] **Step 2: Run** `cd platform/ui && npm ci && npx vitest run` and expect FAIL.
- [ ] **Step 3: Implement** the files above.
- [ ] **Step 4: Run** `platform/check` (which now includes `npm run check`) and expect PASS. Start `uv run python -m core` against a temp config, open `http://127.0.0.1:8765`, raise a Note, and see it in the Inbox as answered (when the Manager clears it).
- [ ] **Step 5: Commit** `feat(ui): Inbox, Projects, Tasks, Raise note, notifications`.

---

### Task 14: End-to-end tests

**Files:**
- Create: `platform/tests/e2e/__init__.py`, `harness.py`, `test_project_flow.py`, `test_paths.py`.

**Interfaces:**
- Config: `repos = ["robbie-sp/demo"]`, `core_repo = "robbie-sp/demo"` (so the platform-gate and restart paths are exercised), `github_sweep_minutes` irrelevant (the tests call `sweep()`).
- Consumes: `build_core`, `run_core` minus uvicorn (the harness runs the subscribers, sessions and sweeps tasks only, and calls the API through `httpx.ASGITransport`), the fake GitHub, fake pi (`config.pi_command = [sys.executable, fake_pi.py]`, with `FakeGitHub.env()` and `FAKE_PI_SCENARIO` in `os.environ`).
- Produces:
  - `harness.CoreUnderTest`: an async context manager.
  - Methods: `api`, `wait_for(pred: Callable[[Session], bool], timeout=20)`, `open_note(kind=None, title_contains=None)`, `answer(note_id, response, text=None)`, `sweep()`, `github: FakeGitHub`.

- [ ] **Step 1: Write the tests** (design § Testing, end to end).

```python
async def test_full_project(cut):
    # scenario: project-plan[breakdown 2 build tasks], plan×2, execute×4, validate[fail, pass, pass], project-plan[empty, change], cleanup…
    await cut.api.post("/api/notes", json={"text": "Project: demo", "repo": "robbie-sp/demo"})
    await cut.answer((await cut.open_note(title_contains="Plan for")).id, "approve")
    await cut.answer((await cut.open_note(title_contains="Task plan")).id, "approve")
    pr_note = await cut.open_note(title_contains="PR ready")       # after validate fail → execute → validate pass
    assert "finding" in pr_note.body_md
    await cut.answer(pr_note.id, "approve")
    await cut.wait_for(lambda db: task(db, 1).state == "done")       # PR merged in fake remote
    # Task 2: comment while held
    await cut.answer((await cut.open_note(title_contains="Task plan")).id, "approve")
    held = await cut.open_note(title_contains="PR ready")
    cut.github.add_comment("robbie-sp/demo", pr_of(2), "robbie-sp", "please rename"); await cut.sweep()
    await cut.wait_for(lambda db: note(db, held.id).state == "cleared")
    await cut.answer((await cut.open_note(title_contains="PR ready")).id, "approve")
    # Note about the project → plan change → approve; then cleanup PR → approve → ProjectCompleted
    ...
    await cut.wait_for(lambda db: project(db).state == "done")
    assert (await cut.open_note(title_contains="Project complete")) is not None
```

  `test_paths.py` covers: `test_failure_retry_then_decide`, `test_needs_input_steer_answer`, `test_merge_failure_reruns_execute` (make the fake gh refuse the merge once via a state flag), `test_restart_recovery` (stop the harness mid-Session with `hang`, restart, and the Step reruns), `test_pr_closed_on_github`, `test_platform_pr_uses_platform_gate`.
- [ ] **Step 2: Run** `uv run pytest platform/tests/e2e -q`. Fix defects in the owning modules, not in tests, until it passes.
- [ ] **Step 3: Run** `platform/check` and expect PASS.
- [ ] **Step 4: Commit** `test(e2e): full Project flow and failure paths`.

---

### Task 15: Deploy

**Files:**
- Create: `deploy/robot-core.service`, `deploy/install.sh`.
- Test: `platform/tests/test_deploy.py`.

**Interfaces:**
- **`robot-core.service`** (systemd user unit):
  - `WorkingDirectory=%h/robot-core`
  - `ExecStart=%h/.local/bin/uv run --project platform python -m core`
  - `Restart=always`, `RestartSec=2`
  - `Environment=PATH=%h/.local/bin:%h/.npm-global/bin:/usr/local/bin:/usr/bin:/bin`
  - `WantedBy=default.target`
- **`install.sh`** (idempotent):
  1. Clones `https://github.com/robbie-sp/robot.git` to `~/robot-core` if absent.
  2. Runs `uv sync`, then `(cd platform/ui && npm ci && npm run build)`.
  3. Writes `~/.config/robot/config.toml` with the defaults if absent.
  4. Copies the unit to `~/.config/systemd/user/`, then `systemctl --user daemon-reload && systemctl --user enable --now robot-core`.
  5. Prints the `loginctl enable-linger $USER` hint.
- [ ] **Step 1: Write the test.** It parses the unit file and asserts `Restart=always` and that `ExecStart` contains `python -m core`. It also runs `bash -n deploy/install.sh`.
- [ ] **Step 2: Implement. Step 3: Run** `platform/check` and expect PASS.
- [ ] **Step 4: Commit** `feat(deploy): systemd user unit and installer`.

---

### Task 16: Write-backs

**Files:**
- Modify: `context/specification.md`, `context/platform-architecture.md`, `CLAUDE.md`.

The list is exactly design § Write-backs.

- [ ] **Step 1: Edit the specification:**
  - §8: add Step, and "a Session works on a Step of a Task or Project".
  - Trigger: "creates Tasks or starts Steps".
  - *action* → **gate** in §5, §6 (*Policy defaults* row, Lifecycle, Evals), §9, §11 (Invariants 3 and 4) and §13.
  - §6 contract: add a Gates row, and Steps under Task types.
  - §13: mark *Approval as a Task state* as answered.
- [ ] **Step 2: Edit the architecture** for each listed section:
  - one log;
  - *action* → gate;
  - capability scope;
  - Intake → Sources and `MaterialArrived` → `ItemArrived`;
  - the §9 "two Tasks" qualification;
  - "capture step" → "capture";
  - a new **Current state** section with v1's shortcuts.
- [ ] **Step 3: CLAUDE.md:** add `platform/`, `apps/` and `deploy/` to Layout, one line each.
- [ ] **Step 4: Verify** with `grep -n -i -w "action\|actions" context/specification.md context/platform-architecture.md`. Every remaining hit must be ordinary English, not the old concept. Also `grep -n "Intake\|MaterialArrived" context/platform-architecture.md` → no hits.
- [ ] **Step 5: Commit** `docs: write back Step, gate, one log, Sources; current state`.

---

### Task 17: Real smoke run on `robbie-sp/robot` (needs the owner)

The run targets `robbie-sp/robot` itself (owner's decision).

v1 isn't merged yet, so the smoke Project's PRs target `main`, which doesn't have `platform/`. The Project must be a **small, genuinely useful change outside `platform/` and `apps/`**, so its merges are real improvements and not throwaway. It will be proposed to the owner at run time.

- [ ] **Step 1: Ask the owner before starting.** This is a confirmation, not a design question. It spends real model cost and opens and merges real PRs on `robot`. Propose the smoke Project (e.g. a stale-reference fix in `robot/` docs) and get a yes.
- [ ] **Step 2: Run Core** from this branch with:
  - a temp `runtime_dir` and port `8766` (so it can't collide with a later installed Core);
  - `repos = ["robbie-sp/robot"]`;
  - `core_repo = "robbie-sp/robot"`.

  Raise the agreed Project and walk every gate in the UI to Project complete, including leaving one PR comment to exercise the comment loop.
- [ ] **Step 3: Fix defects** (each with a regression test in the owning task's tests), then rerun `platform/check`. Commit `fix: smoke-run defects`.

---

### Task 18: Cleanup and PR

- [ ] **Step 1:** Delete `docs/superpowers/specs/2026-11-22-development-app-v1-design.md` and this plan, after confirming that everything lasting is in code, docstrings or the write-backs (design Decision 6).
- [ ] **Step 2: Run** `platform/check` and expect PASS. Commit `chore: remove v1 design and plan (Decision 6)`.
- [ ] **Step 3:** Push the branch and run `gh pr create --base main --title "Platform v1: Core seed + Development app"`. The body summarises what's built, the write-backs, the accepted risks (design § Risks accepted), and how to install (`deploy/install.sh`).
