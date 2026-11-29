# Core completion: sessions, sources and state: design

## Task 1: Session profile: named Skills and AGENTS.md

### Plan

1. **Probe pi first** (throwaway, not committed; findings go in "As built"). With `--mode rpc` or `-p`, `--approve`, and the profile flags, confirm: (a) `--no-skills` also suppresses the skills path in the project's `.pi/settings.json`, while explicit `--skill <dir>` still loads; (b) `--no-context-files` suppresses `AGENTS.md`/`CLAUDE.md` discovery from the cwd upward and from the user's `~/.pi/agent/`; (c) `--append-system-prompt <file>` of the repository's `AGENTS.md` puts its text in the system prompt; (d) `--no-extensions`, `--no-prompt-templates` and `--no-themes` leave nothing else from the machine. If (a) or (b) fail, fall back to running pi with a Session-private `PI_CODING_AGENT_DIR` (empty directory) and record why.
2. **Extend `SessionSpec`** (`platform/core/work/sessions/app.py`) with `skills: list[Path]` (default empty): the Skill directories the Step names, already resolved by the app. Core does not know where Skills live.
3. **Add a profile builder** in `platform/core/work/sessions/harness/` (new `profile.py`): `skill_paths(skills_dir, names)` resolves each name to `<skills_dir>/<name>` and raises `SkillNotFound` (listing the name and the directory) if the directory has no `SKILL.md`; `agents_file(workdir)` returns `<workdir>/AGENTS.md` or raises if missing. Pure functions, no I/O beyond `is_file`.
4. **Change `run_pi`** (`harness/pi.py`) so the command line is, in order: the existing flags, `--no-context-files`, one `--skill <dir>` per `spec.skills`, and `--append-system-prompt <workdir>/AGENTS.md` placed before the app's own system prompt files. `config.pi_args` keeps `--no-extensions --no-skills --no-prompt-templates`; the default gains `--no-context-files` and `--no-themes` if the probe says it exists, so the whole profile is one list in config. A missing Skill or `AGENTS.md` makes the Step fail with a clear error before pi starts (an error `HarnessResult`, as for a pi that cannot start), never a Session that runs without them.
5. **Wire the Development app minimally**: `development/steps.py` fills `skills=` from a per-kind name list that is today empty, and a constant for `apps/development/skills` resolved against the workdir. No prompt is thinned here; that is Development's Task 11. The point is that the seam exists and a Step can name Skills.
6. **Tests** (`platform/tests/sessions/test_harness.py`, new `test_profile.py`, and the Development spec tests), using the existing fake pi that records its argv:
   - argv contains `--no-context-files`, `--skill` for exactly the named Skills in order, and the `AGENTS.md` append, and no other `--skill`;
   - no Skills named gives no `--skill`; an unknown name gives an error result and pi is never started;
   - a missing `AGENTS.md` gives an error result;
   - `test_config.py` default profile list updated;
   - a stub Skills directory in `tmp_path` (one valid `SKILL.md`) is used throughout, so no test depends on real Skill content.
7. **Manual proof, recorded in "As built"**: run a real pi through `run_pi` with a stub directory holding one Skill and a prompt asking it to list its Skills and quote the first line of its context files. Only the named Skill and the repository's `AGENTS.md` appear; the owner's user-level Skills and `~/.pi/agent/AGENTS.md` do not. Then repeat with the real `apps/development/skills/judgement`.
8. Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset. All changes are under `platform/core/` and `platform/tests/`, except the one-line wiring in `apps/development/`, which the roadmap assigns to its Task 11 and which this Task keeps to an empty-by-default hook.

### Design

**Decision: Core passes explicit paths; apps resolve names.** The Standards Task has landed the layout (`apps/development/skills/<name>/SKILL.md`), so no stub layout is needed beyond test fixtures. But Core is domain-free (`test_core_is_domain_free`), so it must not know `apps/development`. The app's `spec()` already builds the Session; it names the Skills and Core's profile builder checks they exist and turns them into `--skill` flags. The roadmap's "from the Standards layout" is met because Development points at that directory. Alternative, a Core-wide Skills directory setting, was rejected: it would put one app's layout in Core config and could not serve a second app.

**Decision: the profile is "disable discovery, then add explicitly".** `--no-skills` and `--no-context-files` turn off everything found from the machine (user settings, packages such as superpowers, parent-directory `AGENTS.md`, `~/.pi/agent/`), and explicit flags add back exactly what the Step names. This is the positive allowlist the roadmap asks for ("exactly the Skills the Step names ... nothing else from the machine") instead of trying to subtract. It also makes the project `.pi/settings.json` irrelevant to Sessions, which fixes the Standards finding that project trust and the working directory decide whether Skills load: Sessions no longer depend on `.pi/` being discovered from the cwd. That is only true if probe (a) confirms `--no-skills` overrides settings; the fallback in step 1 covers it.

**Decision: `AGENTS.md` goes in as an appended system prompt file, not through discovery.** Discovery walks upward and reads user-level files, so it cannot be limited to "the repository's". Appending the file from the workdir (the target repository's worktree, where `AGENTS.md` lives at the root) is exact, and sits alongside the app's system prompt files in a defined order: repository rules first, then the app's common and Step prompts, so Step rules win where they conflict. `CLAUDE.md` is a symlink to the same file and is not loaded separately.

**Decision: fail before starting.** A Step that names a Skill that does not exist, or runs in a repository without `AGENTS.md`, fails with an error. pi itself would silently skip a missing or malformed Skill, so Core checks, and the Step's failure reaches the Manager and the owner as any other failure does. A Session that quietly lacks its procedure is worse than one that does not run.

**Structure.** `SessionSpec.skills` is the only new interface; `profile.py` is the only new module; `pi_args` in `Config` stays the single list of discovery-off flags, so a different harness (a deferred item) replaces `run_pi` and the profile builder together. The container Session (Core Task 13) will mount the same resolved paths, so the spec carries paths rather than names.

**Out of scope.** Thin prompts and Step Skill text (Development Task 11), extensions and tools allowlists (the container Tasks), the Knowledge read-only mount, and any change to the `.pi/settings.json` used by the owner's interactive sessions.

### As built

- Built as planned. `SessionSpec.skills` (default empty); `harness/profile.py` has `skill_paths`, `check_skills` (the same check on already-resolved paths, which `run_pi` uses), `agents_file`, `ProfileError` and `SkillNotFound`. `run_pi` returns an error result (`could not build the Session profile: ...`) before starting pi when a Skill or `AGENTS.md` is missing.
- Command order: existing flags, `--append-system-prompt <workdir>/AGENTS.md`, the app's prompt files, one `--skill` per spec Skill, then `config.pi_args`. Discovery-off flags live only in `pi_args`, whose default gains `--no-themes` and `--no-context-files` (`deploy/install.sh`'s commented example updated).
- Development: `steps.py` has `SKILLS_DIR` (`apps/development/skills`, joined to the workdir) and an empty `STEP_SKILLS` per-kind map. It joins paths without checking, so a bad name fails in `run_pi`, not in `spec()`.
- Test fixtures (fake GitHub repos, echo and test session apps) now write an `AGENTS.md` into the workdir, since it is required.
- Probe/proof with real pi (via `run_pi`, workdir holding a copy of `AGENTS.md`): with a stub Skill the model listed only `stubskill` and only the repository `AGENTS.md`; with the real `apps/development/skills/judgement` it listed only `judgement`. No user-level Skills, packages or `~/.pi/agent/AGENTS.md` appeared, so `--no-skills` and `--no-context-files` do hold against the machine's settings and no `PI_CODING_AGENT_DIR` fallback was needed. Skill paths must be absolute (pi runs in the workdir); Development's are.

## Task 2: Manifest-driven Step sequencing

### Plan

1. **Read first, change nothing:** list every place Development's code decides "which Step next" or "is a gate needed": `tasks.task_step_done`, `tasks.step_accepted`, the `plan` branch `_task_plan_done`, `Manager.pump`'s `steps[0]`, `merge_failed`. Core's `make_step_start_check` and `make_step_accept_check` (`core/work/handlers.py`) already validate kinds and gates; they stay.
2. **Define the judgement contract** in a new `platform/core/work/sequencer.py` (exported from `core.work`): `Advance(input)`, `Rerun(kind, input)` and `Settled`. Add `judge(db, step, result) -> Judgement` to the app Manager's interface (a Protocol in `core/registry/runtime.py` beside `AppRuntime`; the Manager already has a `Subscriber` shape, so `judge` is an extra method on it).
3. **Write the Core sequencer**, a subscriber registered with the work handlers. On `StepDone` of a live Task Step whose status is `done` (not `needs_input`):
   - call `manager.judge`; `Rerun(kind, input)` starts that Step (kind must be in the Task type's `steps`, checked by the existing start check); `Settled` does nothing (the Manager has already acted, for example requested a merge);
   - `Advance(input)`: if the Step's kind has a gate in the Task type's `gates`, submit `StepAcceptRequested` (summary from the outcome) and stop; otherwise start the next kind in `steps` with `input`; if the kind was the last, do nothing (`Advance` past the end is an error the Manager must not return).
   On `StepAccepted`, start the next kind after the accepted Step's kind with `manager.judge`-supplied input (`Manager.input_for(db, task, kind)`, see Design). Starts and accepts are submitted as principal `core:sequencer`, with the Task, Project and Step in the Fact context.
4. **Move Core's start of a Task**: `Manager.pump` still decides *when* a Task starts (one at a time per Project is Development's rule) but asks `core.work.first_step(manifest, task)`; no `steps[0]` indexing in the app.
5. **Refactor Development's Manager** to supply judgements and no sequencing:
   - delete the `plan`/`execute`/`validate` match in `task_step_done` and the `step_accepted` reaction; `Manager.judge` returns `Advance(owner_direction)` after execute, `Advance(StepInput())` after plan (gated) and after accepted, `Rerun("execute", findings)` for a failed verdict within `validate_max_rounds`, and for a pass or exhausted rounds does the comment-execute / `request_merge` work itself and returns `Settled`;
   - `merge_failed` stays as is (a reaction to a non-Step Fact, not a sequence move);
   - the `cleanup` task type has no gate and no plan: `[execute, validate]` works unchanged through the same code.
6. **Manifest:** keep the declarations (`steps`, `gates`) as they are, since they already express `build` and `cleanup` fully. Add manifest validation in `Manifest._check`: every gate key names a kind in that type's `steps`; `steps` are non-empty and have no duplicates (a kind appearing twice would make "next after kind" ambiguous). Do not add new manifest fields.
7. **Tests:**
   - `platform/tests/work/test_sequencer.py` with a fixture app in `tests/fixture_apps`: a type `[a, b, c]` gated on `b`, with a stub Manager whose `judge` is scripted. Cases: advance without gate starts the next Step; a gated Step raises the accept Request and does not start the next; `StepAccepted` starts the next; `Rerun` starts the named Step; `Settled` starts nothing; last Step `Advance` is rejected; `needs_input`, failed and interrupted Steps are not sequenced; a done Step of a closed Task or inactive Project is ignored; a Rerun to a kind not in `steps` fails with `StepKindInvalid`.
   - Manifest tests for the two new validations, including the real `apps/development/manifest.yaml` and `apps/noticeboard`.
   - `test_core_is_domain_free` still passes (the sequencer names no kind).
   - Development's manager tests (`apps/development/tests/manager`) run unchanged; any that fail show a behaviour change, and are fixed in the code, not the test. Add a test that Development's manager module has no reaction on `StepAccepted` and no kind-to-kind transition table.
   - One end-to-end test through the real Development manifest with a fake GitHub: plan → gate held → approve → execute → validate fail → execute → validate pass → merge request, with the same Fact sequence as before the change (compare the type sequence recorded on the old code first).
8. **Docs:** update `context/platform-architecture.md` §24 (remove "Manifest Steps are checked, not driving") and mention the rule in the section on Managers/Steps; update `context/development/architecture.md` only if it describes the Manager as sequencing. Then `platform/check`, with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset.

### Design

**Goal.** Core, not Development's Manager, runs the sequence of Steps and gates that an app's manifest declares for a task type. The Manager only judges what a finished Step's outcome leads to. This is platform-architecture §24 ("Manifest Steps are checked, not driving") closed, and roadmap Task 7. It is for the platform owner, and for Development's Task 6, which adds Step kinds and must be able to do so by editing the manifest, not Core or Manager code.

**Must be true when done**
- Which Step follows a done Step, and whether a gate sits between them, is decided in Core from `steps` and `gates` of the Task type. No Step kind name appears in Core (`test_core_is_domain_free`) or in a kind-to-kind table in Development.
- The Manager answers one question per done Step: what does this outcome lead to (go on, redo a Step, or something that is not a Step such as a merge request).
- `build` and `cleanup` are expressed in the manifest and behave exactly as today: same Facts in the same order.
- A manifest whose gates or steps are inconsistent is rejected at load.

**Current state**

```
StepDone ──► Development Manager (REACTIONS)
               task_step_done: match kind
                 plan     -> hold for gate            (hard-coded kind names)
                 execute  -> start "validate"
                 validate -> start "execute" | merge request
             StepAccepted ──► step_accepted: start "execute"
             pump: steps[0] of the manifest for a new Task
Core: only checks a requested Step's kind and gate are in the manifest
      (make_step_start_check, make_step_accept_check)
```

The manifest lists `steps` and `gates`, but they are a validation list. The order lives in Manager code.

**Desired state**

```
StepDone ──► Core sequencer ── asks ──► Manager.judge(step, result)
               │                          returns Advance(input) | Rerun(kind, input) | Settled
               ├─ Advance, kind gated   -> StepAcceptRequested, stop
               ├─ Advance, not gated    -> start next kind in `steps`
               ├─ Rerun                 -> start that kind
               └─ Settled               -> nothing (Manager acted, e.g. merge request)
StepAccepted ─► Core sequencer ── Manager.input_for(task, kind) ──► start next kind
Manager.pump: decides WHEN a Task starts; Core supplies the first kind
```

What changes: a new Core module `core/work/sequencer.py` and a `judge`/`input_for` interface on the app Manager; Development's Manager loses its sequencing (the kind `match`, the `StepAccepted` reaction, `steps[0]`) and keeps the judgement; `Manifest._check` gains two validations. What stays: manifest fields, Fact types, Core's start and accept checks, `merge_failed`, failure and `needs_input` handling, Task scheduling in `pump`.

**Key interfaces** (new)

```python
# core/work/sequencer.py
Advance(input: dict)            # go to the next declared kind (via its gate)
Rerun(kind: str, input: dict)   # start a declared kind again
Settled()                       # the Manager has already acted
Judgement = Advance | Rerun | Settled

# Manager protocol, core/registry/runtime.py
def judge(self, db, step, result) -> Judgement: ...
def input_for(self, db, task, kind) -> dict: ...   # input after an accepted gate
# core/work: first_step(manifest, task) -> str
```

**Failure and edge behaviour**
- `needs_input`, failed and interrupted Steps are not sequenced (the Manager still handles them as today).
- A done Step of a closed Task or inactive Project is ignored, as `start_step` does now.
- `Advance` after the last kind, or `Rerun` to a kind not in `steps`, is rejected (the latter by the existing start check, `StepKindInvalid`); the Step fails visibly rather than silently stalling.
- A manifest with a gate on a kind not in `steps`, empty `steps`, or a kind twice is rejected at load.

**Decisions**

**Decision: Core owns the sequence, the Manager owns judgement.** The manifest says which Steps a type has, in order, and which kinds are gated. Core therefore does the mechanical part: after a done Step, go on to the next declared kind, passing through the declared gate. What an outcome *means* (a failed validate sends work back to execute; a pass leads to a merge request, which is not a Step) stays in the Manager, because it depends on the domain. This is the split §24 states and the roadmap asks for.

**Decision: a three-valued judgement, not a transition table in the manifest.** `Advance`, `Rerun(kind)` and `Settled` cover everything Development does today: plan→execute, execute→validate, validate→execute (loop), validate→merge. Putting loops and exits into the manifest as data (a graph) was rejected: it would need a conditions language for verdicts and rounds, and the manifest would start encoding Development's policy. Linear `steps` plus a Manager that may redirect is enough, and Development's Task 6 (more Step kinds) adds entries to `steps` and `gates` without Core code.

**Decision: the Manager supplies the next Step's input.** The input is app data (`StepInput` carries feedback, findings, comments) which Core cannot build. `judge` returns it with `Advance`; after a gate, when the owner has accepted, Core calls `Manager.input_for(db, task, kind)` (Development returns an empty `StepInput` for execute). Core treats input as an opaque JSON object, as `StepStartRequested.input` already does.

**Decision: Core stays out of when a Task starts.** Per-Project one-at-a-time scheduling and the Task's `ready` choice remain the Manager's `pump`; Core only supplies the first kind. Concurrency across Sessions is a later Task (9). Failure handling, retries, `needs_input` and the owner's Note replies also stay in the Manager: they are reruns of the *same* Step, not sequence, and `on_failure` is still a single manifest value.

**Why behaviour stays the same.** The ordering hazard is two subscribers reacting to one Fact. The sequencer reacts to `StepDone`, and the Manager's `pump` waits for the last Fact of the Project's log (`_later_project_facts`), so the Steps the sequencer starts are visible before the pump runs and `project_busy` holds. The same Fact-order comparison in the end-to-end test guards it. The Manager must not also start a Step on the `StepDone` it now answers with `judge`; `judge` is called by the sequencer only, not from `REACTIONS`.

**Open risk to check early:** that `core:sequencer` as a principal passes Policy and router checks like `manager:development` does for `StepStartRequested` and `StepAcceptRequested`; if the router restricts those Requests to Managers, add the principal to Core's own list rather than making the Manager forward. Also that `Manager` gets the Task closed/inactive checks it has in `start_step` — the sequencer reuses the same check (moved into `core.work`).

**Out of scope.** New Step kinds, Project-level sequencing (`project_steps` stays a list; Project plan is started by the Manager, which Development Tasks 6 and 10 revisit), per-type failure policies, Triggers, and the front-door app.

**Open question, assumed:** whether Core may submit Step starts and accepts as its own principal `core:sequencer`. Assumed yes; if the router limits those Requests to Managers, the principal is added to Core's list rather than having the Manager forward them. Checked first in the Plan.

### As built

- `core/work/sequencer.py`: `Advance`, `Rerun`, `Settled`, `first_step` and the `Sequencer` subscriber, registered in `build_core` beside the Managers (`SequencedManager` protocol: `judge`, `input_for`). `AppRuntime.manager` returns it.
- Departure: scope. `StepStartRequested` and `StepAcceptRequested` now allow principal `core:sequencer` as well as Managers (`core/policy/scope.py`); the sequencer's Requests therefore carry that principal, not `manager:development`. One Development test asserted the old principal and was updated.
- Departure: the sequencer is a separate subscriber, so it is not ordered against the Manager. The Manager's `pump` is still safe: a Task stays active until it completes, so `project_busy` holds between a Step and the next.
- Development: `tasks.judge` replaces `task_step_done`/`step_accepted`; `Manager.judge` and `input_for` wrap it; the `StepAccepted` reaction and `steps[0]` are gone (`pump` uses `first_step`). The noticeboard Manager and the echo fixture implement the two methods (noticeboard raises: it has no Tasks).
- `Manifest._check` rejects empty `steps`, repeated kinds and gates on kinds outside `steps`.
- Tests: `tests/work/test_sequencer.py` over a new fixture app in `tests/fixture_seq_apps/seq` (a separate directory, as `tests/fixture_apps` is asserted to hold only `echo`); manifest tests; `apps/development/tests/manager/test_mgr_sequence.py` compares the Fact type sequence of a full flow with the one recorded on the old code, and checks the Manager holds no sequencing.
- Docs: `platform-architecture.md` §24 line removed; Manager rule added to §7. `development/architecture.md` already described the Manager as judging; unchanged.


## Task 3: Capability broker core

### Plan

1. **Read first, change nothing:** `core/route/router.py` (`submit`, `register`, `assert_complete`), `core/policy/scope.py`, `core/work/handlers.py` (the `TaskCreateRequested` handler and its checks), `core/work/sessions/runner.py` (where `ROBOT_*` env is set), `core/wiring.py` (the loops `run_core` starts), and `tests/fakes/fake_pi.py`.
2. **New Facts and Requests** in `core/broker/facts.py`:
   - `ToolCalled` (Fact: `tool`, `outcome` of `ok`, `denied` or `error`, `detail`, and the Session id), which is the record of every call;
   - `DomainRequestPublishRequested` (Request: `need`, a name in the domain's own terms, and a JSON `content`);
   - `DeliverableStageRequested` (Request: `kind`, `title`, `body`, and the `gate` it will wait at, declared by the app) and the Fact `DeliverableStaged` (artifact path). The body is written under `<runtime>/artifacts/deliverables/<request_id>/`, and the Request carries the path, not the bytes.
   Handlers for these two Requests live in Core (`core/broker/handlers.py`) and only record: they write the artifact and append `DomainRequestPublished` and `DeliverableStaged`. Creating child Tasks for a domain request, and applying a Deliverable, are later Tasks.
3. **Policy scope** (`core/policy/scope.py`): add the two new Request types, and add a principal `session:*` (wildcard like `manager:*`, so `in_scope` takes one more prefix rule) to them and to `TaskCreateRequested`. Add `may_read_history(principal, app, fact_app)`, a pure function beside `in_scope`. `assert_complete` stays the guard that every scoped type has a handler.
4. **The broker** in `core/broker/` (new package, exported from `core`):
   - `tools.py`: a `Tool` is a name, a description, a JSON-schema for its arguments, and a function `(services, session, args) -> result`. The four Tools are `read_history` (filters: `after_id`, `types`, `limit` up to 200; returns Facts as JSON), `publish_domain_request`, `create_task` (builds `TaskCreateRequested` with `project_id` None unless given; the app comes from the Session) and `stage_deliverable`. Tools that change anything do so by `router.submit`, never by writing tables.
   - `server.py`: `Broker` serves one Unix socket per Session at `<runtime>/broker/<session_id>.sock`, mode 0600 in a 0700 directory, opened by the runner before pi starts and removed when the Session ends. The identity of the caller is the socket, so a call carries no token and no Session id the agent could change. The wire protocol is MCP's subset: JSON-RPC 2.0, one message per line, methods `initialize`, `tools/list` and `tools/call`. Hand-written, no new dependency (see Design).
   - `session.py`: `BrokerSession(session_id, step_id, task_id, app, principal)`, loaded from the Session's rows when the socket is opened. The principal is `session:<app>`.
   - Dispatch for each `tools/call`, in order: unknown Tool is an error; arguments validated against the Tool's model (an invalid call is an `error` result, not a crash); the Tool runs in `services.transaction()`, so the Request, its Facts and the `ToolCalled` Fact commit together. A `ScopeDenied` or a rejecting validator rolls that back, then a second short transaction records `ToolCalled(outcome="denied" or "error")`, so a denied call still leaves a record. A held Request returns `{"held": true}` to the agent, not an error.
5. **Run it in Core, optionally.** `Config.broker_enabled: bool = False` (default off, so the existing host path is untouched and the broker is "not yet mandatory"). When on, `Broker.run()` is a loop in `run_core`'s task group, and `SessionRunner` calls `broker.open(session_id)` after `SessionStarted` and `broker.close(session_id)` when it ends, and adds `ROBOT_BROKER_SOCKET` to the Session's env. The env var is the only change to what a Session sees; no Step prompt mentions it.
6. **A test Session client**: `core/broker/client.py`, about 40 lines, a synchronous JSON-RPC client over the socket (`call(tool, **args)`), used by the tests and later by the container's pi bridge. Under `tests/fakes/`, extend the fake pi with a mode that reads `ROBOT_BROKER_SOCKET` and makes the calls a script asks for, so a Session run through `SessionRunner` exercises the broker end to end.
7. **Tests** (`platform/tests/broker/`):
   - `test_tools.py`: each Tool through the broker with a real in-memory database: `read_history` pages and filters; `create_task` makes a Task of the Session's app, with the Session's principal and Task and Step ids in the Fact context; `publish_domain_request` and `stage_deliverable` write their artifact and Facts.
   - `test_policy.py`: a Session principal is denied a Request outside its scope (for example `NoteRaiseRequested`, `PrMergeRequested`, `TaskAbandonRequested`) and `read_history` of another app's Facts is refused; the denial leaves `ToolCalled(outcome="denied")` and no Request Fact; an app with a gate pinned at always-ask has `stage_deliverable` held, and the agent sees `held`.
   - `test_server.py`: over a real Unix socket: `initialize`, `tools/list`, `tools/call`; malformed JSON, an unknown method and an unknown Tool give JSON-RPC errors and the connection stays usable; the socket file mode is 0600 and its directory 0700; two Sessions' sockets give each its own identity; a closed Session's socket is gone and `call` fails.
   - `test_runner_integration.py`: with `broker_enabled`, a fake pi Session reads History, creates a Task and stages a Deliverable; the Facts, the `ToolCalled` records and the Step outcome are as expected; with it off, no socket and no `ROBOT_BROKER_SOCKET`.
   - Existing router and scope tests: `assert_complete` passes, and `tests/test_core_is_domain_free.py` passes (the broker names no app or Step kind).
8. **Docs:** in `context/platform-architecture.md` §24, narrow the "no capability broker" line to say the broker exists but is optional and records the calls; trust tracking is Task 4 (roadmap Task 3) and the mount and network lock are the container Tasks. Add the Tool list and socket rule to the broker's row in §7 only if it is not already there. Then run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset.

### Design

**Goal.** A Session can reach Core only through a broker that turns each Tool call into a Request on the ordinary route, so Policy's capability scope decides it and History records it. This is roadmap Task 2 and the base for trust tracking (3), the container (5) and the cut-over (6). It is for the platform owner now, and for Development's agent Sessions once containers make the broker mandatory.

**Must be true when done**
- Four Tools work for a test Session: read History, publish a domain request, create a Task and stage a Deliverable.
- Each call is decided by Policy as a Request from principal `session:<app>`, through `Router.submit`; nothing in the broker writes a table other than by a handler.
- Every call, allowed, held, denied or failed, leaves a `ToolCalled` Fact tied to the Session, Step and Task.
- A Session cannot name its own identity or app; both come from the socket it connected to.
- With `broker_enabled` off (the default), Core behaves as before.

**Current state.** Sessions run pi on the host with `ROBOT_*` env vars and no route to Core. The route and Policy exist for Managers, the owner and Core's own principals; no principal stands for a Session, and there is no Request for a domain request or a Deliverable (staging is today implicit in "a pull request not yet merged").

**Desired state**

```
pi in Session ──JSON-RPC──► <runtime>/broker/<session>.sock
                               │ identity = which socket
                               ▼
                        Broker: tool lookup, argument validation
                               │ router.submit(Request, ctx{principal=session:<app>, step, task})
                               ▼
              Policy.decide (scope, then autonomy at the gate) ──► handler ──► Facts
                               │
                        ToolCalled Fact (ok | denied | error), always
```

**Decisions**

**Decision: one Unix socket per Session; the socket is the identity.** The agent never says who it is, so it cannot claim another Session's Task or app. A shared socket with a token was rejected: the token sits in the agent's environment and could be read from `/proc` or leaked into a prompt, while a file-mode-protected socket needs nothing the agent can pass on. For the container (Task 5), the Session's socket is bind-mounted into it, and the host path works today with the same socket. A TCP port is not needed on one machine.

**Decision: MCP's subset over JSON-RPC, written by hand.** The architecture says the broker is the MCP adapter and pi talks MCP, so the wire format is MCP's: `initialize`, `tools/list`, `tools/call`, one JSON message per line. The three methods are small; the official SDK was rejected for now because it brings an async server, HTTP transports and a dependency for a surface this small, and the Tools sit behind our own `Tool` type, so the SDK can replace `server.py` later without touching them. Whether pi speaks MCP directly or needs a small bridge to reach a Unix socket is a question for the container spike (Task 5) and does not change this Task.

**Decision: a `session:<app>` principal, with its own scope entries.** Session principals are not Managers (the Manager role is recognised from the manifest, §7) and must not pass `manager:*` checks, or a Session could raise Notes or merge pull requests, breaking Invariants 1 and 4. So `SCOPE` gains `session:*` only on the three Requests a Session may make: `TaskCreateRequested`, `DomainRequestPublishRequested`, `DeliverableStageRequested`. Everything else is denied by default, because scope is an allowlist. When an agent Manager Session exists (Development Task 10) it is started with a Manager principal by the broker; that is a one-line change in `session.py` once the Manager task types are declared, and is not done here.

**Decision: capability scope is Policy's, not the broker's.** The "offered tool list is a convenience; the Route's decision is authoritative" rule (architecture §8) holds: the broker lists the four Tools to every Session, and does not filter by app. The only checks in the broker are argument shape and, for `read_history`, `may_read_history`, a pure function in the policy package that for now lets a Session read Facts of its own app and Core's own, and no other app's. Declared Tools from manifests (`capabilities.consumed.tools`, such as `github`) are not served here; they arrive with Task 6's cut-over.

**Decision: domain requests and Deliverables get real Request types now, handled by recording.** The roadmap names these Tools, so something must be submitted. Each is a new Request with a handler that only writes an artifact and appends a Fact. Creating child Tasks for a domain request, gathering answers and applying a Deliverable at its gate are the Task engine's and the apps' work later; recording first gives the Tools a stable contract and trust stamping (Task 3) a Request to stamp. The gate for `stage_deliverable` is named by the Request (`gate()` returns it), so Policy's autonomy applies as for any gated Request.

**Decision: record denials in a second transaction.** A denied call raises inside the route and rolls its transaction back, taking the audit record with it. The broker therefore records `ToolCalled` for `denied` and `error` outcomes in a separate transaction after rollback, and for `ok` in the same one as the effect. A crash between the two loses at most the denial record, never an effect without its record.

**Decision: off by default behind `broker_enabled`.** "Not yet mandatory" means the host path is unchanged. The runner is the only place that touches it, and the flag goes when Task 6 removes the host path.

**Failure and edge behaviour**
- Socket cannot be opened: the Session still starts without `ROBOT_BROKER_SOCKET`, and the failure is logged; the broker is optional now. (Task 5 makes this fail the Step.)
- Malformed message or unknown method: a JSON-RPC error; the connection stays open. A call after the Session ended: no socket, so a connection error.
- A handler that raises: `error` result, transaction rolled back, `ToolCalled(error)` recorded, Core keeps serving.
- On Core restart, `SessionRunner.recover` already ends running Sessions; stale socket files are deleted at start.
- Large arguments: lines over 1 MiB are refused; `read_history` is capped at 200 Facts a call.

**Out of scope.** Trust tracking and stamping (Task 3 of the Lane, "Trust tracking in the broker"), the model gateway, containers and any network lock, Tool servers and manifest-declared Tools, git and GitHub Tools, the sweep Tool, making the broker mandatory, child Tasks for domain requests, and applying Deliverables.

**Open questions, assumed.** (1) Session principal named `session:<app>`; the owner may prefer another name, which is a rename in `scope.py` and `session.py`. (2) Sessions may create Tasks without the owner's approval at the Request level; the trust threshold (Tasks 3 and 11 of the roadmap) is what later holds them. (3) The History read scope is "own app plus Core"; widening to Facts a Session's Policy grants needs the trust and Policy work.
