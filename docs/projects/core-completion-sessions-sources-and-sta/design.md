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

### Design

**Goal.** A Session reaches Core only through a broker that turns each Tool call into a Request on the ordinary route, so Policy's capability scope decides it and History records it. This is roadmap Task 2. It is for the platform owner now; Task 7 (trust tracking), Task 13 (container) and Task 14 (cut-over) build on it, and Development's agent Sessions use it once the broker is mandatory.

**Must be true when done**
- A test Session can call four Tools: read History, publish a domain request, create a Task, stage a Deliverable.
- Every call is a Request from principal `session:<app>` through `Router.submit`; Policy's scope decides it. The broker writes no table itself; only handlers do.
- Every call, whether allowed, held, denied or failed, leaves a `ToolCalled` Fact tied to the Session, Step and Task.
- A Session cannot name its own identity or app; both come from the connection it made.
- With `broker_enabled` off (the default), Core behaves exactly as before.

**Constraints.** Capability scope is Policy's decision and the offered Tool list is only a convenience (architecture §8). Core names no app or Step kind (`test_core_is_domain_free`). A Session is not a Manager and must not pass `manager:*` checks (Invariants 1 and 4).

**Current state.** Sessions run pi on the host with `ROBOT_*` env vars and no route to Core. The route and Policy serve Managers, the owner and Core's own principals. No principal stands for a Session, and no Request exists for a domain request or a Deliverable.

**The result**

```mermaid
flowchart LR
  pi["pi in Session"] -- "JSON-RPC, one line per message" --> sock["runtime/broker/SESSION.sock<br/>(identity = which socket)"]
  sock --> B["Broker<br/>find Tool, validate arguments"]
  B -- "router.submit(Request)<br/>principal session:APP, Step, Task" --> P["Policy: scope, then autonomy at the gate"]
  P --> H["Handler"] --> F[("Facts")]
  B -- "always" --> TC["ToolCalled: ok / denied / error"] --> F
```

```mermaid
sequenceDiagram
  participant S as Session (pi)
  participant B as Broker
  participant R as Router + Policy
  participant D as History
  S->>B: tools/call create_task {...}
  B->>R: submit TaskCreateRequested as session:app
  alt in scope
    R->>D: TaskCreated + ToolCalled(ok), one transaction
    B-->>S: result
  else out of scope
    R-->>B: ScopeDenied (rolled back)
    B->>D: ToolCalled(denied), second transaction
    B-->>S: error result
  end
```

What is new: a `core/broker/` package (Tools, server, per-Session identity, client), three Request types, two Facts besides `ToolCalled`, a `session:*` scope entry, and one optional runner hook. What stays: the router, Policy, the host Session path, and every existing principal.

**Key interfaces**

```python
# Tools (all take the Session's identity from the socket, never from arguments)
read_history(after_id=0, types=None, limit=50)   # limit <= 200; returns Facts as JSON
publish_domain_request(need: str, content: dict)  # need in the domain's own terms
create_task(type: str, title: str, ..., project_id=None)   # app comes from the Session
stage_deliverable(kind: str, title: str, body: str, gate: str)

# New Requests and Facts (core/broker/facts.py)
DomainRequestPublishRequested -> DomainRequestPublished
DeliverableStageRequested     -> DeliverableStaged(artifact_path)
ToolCalled(tool, outcome: "ok"|"denied"|"error", detail, session_id)

# Policy (core/policy/scope.py)
may_read_history(principal, app, fact_app) -> bool   # pure, beside in_scope
```

Wire format: MCP's subset over JSON-RPC 2.0, one message per line, methods `initialize`, `tools/list`, `tools/call`. One Unix socket per Session at `<runtime>/broker/<session_id>.sock`, mode 0600 in a 0700 directory. Configuration: `Config.broker_enabled: bool = False`. The Session's env gains `ROBOT_BROKER_SOCKET`; no Step prompt mentions it.

**Decisions**

**One Unix socket per Session; the socket is the identity.** Chosen so the agent never says who it is and cannot claim another Session's Task or app. Rejected: one shared socket with a token, because the token sits in the agent's environment and can leak from `/proc` or a prompt. Rejected: a TCP port, unneeded on one machine. For the container (Task 13) the Session's socket is bind-mounted in; the host path uses the same socket today.

**MCP's subset, hand-written.** The architecture makes the broker the MCP adapter, so the wire format is MCP's. Three small methods do not justify the official SDK's async server, HTTP transports and dependency. Tools sit behind our own `Tool` type, so the SDK can replace the server later without touching them. Whether pi speaks MCP over a Unix socket directly or needs a bridge is for the container spike (Task 13).

**A `session:<app>` principal with its own scope entries.** `SCOPE` gains the wildcard `session:*` on exactly three Requests: `TaskCreateRequested`, `DomainRequestPublishRequested`, `DeliverableStageRequested`. Scope is an allowlist, so everything else (Notes, pull-request merges, abandoning Tasks) is denied by default. Rejected: reusing `manager:*`, which would let a Session raise Notes or merge. An agent Manager Session (Development Task 10) will get a Manager principal later; that is a one-line change in `session.py`.

**The broker lists the same four Tools to every Session and does not filter by app.** Policy's decision is authoritative. The broker's own checks are argument shape and, for `read_history`, `may_read_history`: a Session reads Facts of its own app and Core's own, not another app's. Widening that needs the trust and Policy work. Manifest-declared Tools (`capabilities.consumed.tools`, such as `github`) arrive with the cut-over (Task 14).

**Domain requests and Deliverables become real Request types, handled by recording.** The roadmap names these Tools, so something must be submitted. Each handler writes an artifact (Deliverable body under `<runtime>/artifacts/deliverables/<request_id>/`; the Request carries the path, not the bytes) and appends a Fact. Creating child Tasks from a domain request and applying a Deliverable are later work. Recording first gives Task 7 a Request to stamp. The Request names its gate (`gate()`), so autonomy applies as for any gated Request.

**Record denials in a second transaction.** A denial raises inside the route and rolls back its transaction, taking an audit record with it. So `ok` is recorded in the same transaction as the effect, and `denied` or `error` in a short second one after rollback. A crash between the two can lose a denial record, never an effect without its record.

**Off by default behind `broker_enabled`.** "Not yet mandatory" means the host path is unchanged. Only the runner touches the flag, and it goes in Task 14.

**Failure and edge behaviour**
- Socket cannot be opened: the Session starts without `ROBOT_BROKER_SOCKET` and the failure is logged. (Task 13 makes it fail the Step.)
- Malformed JSON, unknown method or unknown Tool: a JSON-RPC error; the connection stays usable. Invalid arguments: an `error` result, not a crash.
- A held Request returns `{"held": true}` to the agent, not an error.
- A handler that raises: transaction rolled back, `ToolCalled(error)` recorded, Core keeps serving.
- A call after the Session ended: the socket is gone, so the connection fails. After a Core restart, `SessionRunner.recover` ends running Sessions and stale socket files are deleted at start.
- Lines over 1 MiB are refused; `read_history` returns at most 200 Facts a call.

**Out of scope.** Trust tracking and stamping (Task 7), the model gateway (Task 8), containers and network lock (Tasks 13, 14), manifest-declared Tools, git and GitHub Tools, the sweep Tool, making the broker mandatory, child Tasks for domain requests, applying Deliverables.

**Open questions, assumed.** (1) The principal is named `session:<app>`; renaming is a change in `scope.py` and `session.py`. (2) Sessions may create Tasks without owner approval at the Request level; the trust threshold (Tasks 7 and 11) is what later holds them. (3) History read scope is "own app plus Core".

### Plan

Each step is test-first and depends only on earlier ones. Order puts a working call end to end early (steps 2 to 4) and the runner hook, which touches existing code, after the broker works alone.

1. **Read first, change nothing.** `core/route/router.py` (`submit`, `register`, `assert_complete`), `core/policy/scope.py`, `core/work/handlers.py` (`TaskCreateRequested` handler and its checks), `core/work/sessions/runner.py` (where `ROBOT_*` env is set), `core/wiring.py` (`run_core` loops), `tests/fakes/fake_pi.py`. Confirm `Router.submit` accepts a principal string and a context carrying Session, Step and Task ids; if not, note the smallest change here before step 2.
2. **Facts, Requests, scope.** Add `core/broker/facts.py` (`ToolCalled`, `DomainRequestPublishRequested`/`DomainRequestPublished`, `DeliverableStageRequested`/`DeliverableStaged`) and `core/broker/handlers.py` (record only, as in Design). In `core/policy/scope.py`, add the `session:*` principal on the three Requests (one more prefix rule in `in_scope`) and `may_read_history`. Tests first, in `tests/broker/test_policy.py`: a `session:app` principal is in scope for the three and denied `NoteRaiseRequested`, `PrMergeRequested`, `TaskAbandonRequested`; `may_read_history` allows own app and Core, refuses another app; `assert_complete` passes.
3. **Tools and dispatch without a socket.** `core/broker/tools.py` (the `Tool` type and the four Tools), `core/broker/session.py` (`BrokerSession`, loaded from the Session's rows), and a `dispatch(session, tool, args)` in `core/broker/server.py` implementing the order: unknown Tool, argument validation, run in `services.transaction()`, record `ToolCalled`, and on `ScopeDenied` or error roll back and record in a second transaction. Tests first in `tests/broker/test_tools.py` and `test_policy.py` with a real in-memory database:
   - `read_history` pages by `after_id`, filters by `types`, caps at 200, refuses another app's Facts;
   - `create_task` makes a Task of the Session's app, with the Session principal, Task id and Step id in the Fact context;
   - `publish_domain_request` and `stage_deliverable` write their artifact and Facts;
   - a denied call leaves `ToolCalled(denied)` and no Request Fact; a handler error leaves `ToolCalled(error)`;
   - an app with a gate pinned at always-ask has `stage_deliverable` held and the result is `{"held": true}`.
4. **Socket server and client.** Finish `server.py`: `Broker.open(session_id)`, `close(session_id)`, `run()`; one socket per Session, directory 0700, file 0600, stale sockets removed at start, lines over 1 MiB refused, `initialize`/`tools/list`/`tools/call`. Add `core/broker/client.py` (about 40 lines, synchronous, `call(tool, **args)`). Export from `core`. Tests first in `tests/broker/test_server.py`, over a real socket: the three methods; malformed JSON, unknown method and unknown Tool give JSON-RPC errors and the connection still works; modes 0600 and 0700; two Sessions' sockets give each its own identity; after `close` the socket is gone and `call` fails.
5. **Runner and wiring.** Add `Config.broker_enabled` (default False). When on, `run_core` runs `Broker.run()` in its task group; `SessionRunner` calls `broker.open` after `SessionStarted`, adds `ROBOT_BROKER_SOCKET` to the env, and calls `broker.close` when the Session ends. A failed `open` is logged and the Session starts without the variable. Extend `tests/fakes/fake_pi.py` with a mode that reads `ROBOT_BROKER_SOCKET` and makes the calls a script asks for. Tests first in `tests/broker/test_runner_integration.py`: with the flag on, a fake pi Session reads History, creates a Task and stages a Deliverable, and the Facts, `ToolCalled` records and Step outcome are as expected; with it off, there is no socket and no `ROBOT_BROKER_SOCKET`; a forced `open` failure still starts the Session.
6. **Docs.** In `context/platform-architecture.md` §24, narrow the "no capability broker" line: the broker exists, is optional and records calls; trust tracking is Task 7 and the mount and network lock are Tasks 13 and 14. Add the Tool list and socket rule to the broker's row in §7 only if absent.
7. **Verify.** Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset. Check against the design's requirements: the four Tools work (steps 3 and 5); every call leaves `ToolCalled` (step 3); identity comes from the socket (step 4); the default is unchanged (step 5, and the existing suite including `test_core_is_domain_free` passing unmodified).

### As built

Built as designed, in `core/broker/` (`facts.py`, `handlers.py`, `session.py`, `tools.py`, `dispatch.py`, `server.py`, `client.py`), with `session:*` scope on the three Requests, `may_read_history` in `core/policy/scope.py`, `Config.broker_enabled`, and the runner and `run_core` hooks. Departures and details:

- **`read_history` is a direct read, not a Request.** It changes nothing, so it has no Request to route. It is limited by `may_read_history` (own app and Core's, filtered in the query so paging stays correct) and still leaves a `ToolCalled`.
- **The Deliverable body travels in the Request.** The handler writes it to `<runtime>/artifacts/deliverables/<request_id>/body.md` and `DeliverableStaged` carries the path; the Request cannot carry the path, as the id the directory is keyed by is the Request's own. Domain requests write no artifact: their content is a small JSON object kept in `DomainRequestPublished`.
- **`DeliverableStageRequested` names its gate in `gate_name`**, since `gate()` is the Request's method. The Tool checks the gate is one of the app's manifest `gates` before submitting.
- **`create_task` also checks** that a given `project_id` belongs to the Session's app.
- **A held call is `ToolCalled(ok)` with detail `held`.** An unknown Tool is recorded as `error` and answered with a JSON-RPC error.
- **The Broker deletes stale sockets when it is made**, not in `run()`, so `open` called before `run` starts cannot race with the cleanup. `open` is `async`, called by the runner after `SessionStarted`; `close` runs in a `finally` when the Session's process ends.
- **`SCOPE` grew from 23 to 25 entries** (`TaskCreateRequested` gained `session:*`; two new Requests).
- Tests: `tests/broker/` (policy, tools and dispatch, socket server, runner integration with a fake pi mode `broker_calls`).


## Task 4: Triggers held as data

### Design

**Goal.** A Trigger, the standing rule by which work arises, is a row in `core.db`, created from an app's manifest at install and by Request, and fired by Core's Scheduler under a missed-fire rule. This is roadmap Task 8 and platform-architecture §9. It is for the platform owner now; Development's agent Manager Triggers (Development Task 10), Task 5's Source-trust Triggers and the platform app's Triggers rely on it.

**Must be true when done**
- An app declares `triggers` in its manifest; install makes them rows. A changed manifest updates the rows and a dropped Trigger's row goes. Nothing is rebuilt from code at startup: after a restart the rows already there are what fires.
- Three kinds work: **schedule** (every N minutes, or daily at a time), **event** (a Fact of a named type whose payload matches simple filters, such as an `ItemArrived` on a channel from a trusted originator) and **on-request** (fired by a Request).
- A firing creates a Task or starts a Step, as a Request on the ordinary route from principal `core:scheduler`, so Policy's scope and the gates decide it as for any other principal.
- A schedule Trigger that fell due while Core was down follows its missed-fire rule: `run_once` (the default) fires once on recovery, `skip` records the miss and waits for the next slot.
- Every firing, miss and failed firing is a Fact. A firing happens once: its record and its effect commit together.
- A paused app's Triggers do not fire.

**Current state.** No Trigger exists in code or manifest: `Manifest` has no `triggers`, and the only periodic loop is the sweep's `SweepSchedule`. The architecture's "held in `core.db` and rebuilt at startup" describes something never built (§24: "Triggers are not held as data"). Apps that need work to arise today have a Manager reacting to Facts in code.

**The result**

```mermaid
flowchart LR
  M["manifest.yaml<br/>triggers:"] -- "install: TriggerCreate/Update/Remove<br/>as core:registry" --> R["Router + Policy"]
  O["owner or Manager<br/>TriggerCreateRequested<br/>TriggerFireRequested"] --> R
  R --> T[("triggers table<br/>core.db")]
  K["tick every 30 s"] -- "schedule due?" --> S["Scheduler"]
  L["Fact log"] -- "event: type + filters" --> S
  T --> S
  S -- "TriggerFired, then<br/>TaskCreateRequested or StepStartRequested<br/>as core:scheduler" --> R
```

```mermaid
sequenceDiagram
  participant S as Scheduler tick
  participant D as triggers row
  participant R as Router
  S->>D: due rows of live apps (next_fire_at <= now)
  alt late by more than the grace, rule skip
    S->>R: TriggerMissed(due_at, next_fire_at)
  else on time, or late with run_once
    S->>R: TriggerFired(next_fire_at, late), then the action Request
    Note over S,R: in a savepoint: a failing action rolls back to<br/>TriggerFailed, and next_fire_at still moves on
  end
```

What is new: a `core/triggers/` package (rows, Facts, Requests, the Scheduler, the manifest sync), `triggers` in the manifest, an alembic migration, one loop in `run_core`, one subscriber in `build_core` and scope entries. What stays: the router, the sequencer, `SweepSchedule` (the sweep is not an app Trigger; it stays a Core loop), Task and Step handlers, and every existing manifest, which simply has no Triggers yet.

**Key interfaces**

```yaml
# manifest.yaml, new optional field (default none)
triggers:
  - name: daily-review                 # unique within the app
    kind: schedule
    daily_at: "07:00"                  # or every_minutes: 30; tz optional, default UTC
    missed: run_once                   # or skip; default run_once
    action: {create_task: {task_type: review, title: "Review for $date", description: "..."}}
  - name: github-item
    kind: event
    fact: ItemArrived
    where: {channel: github, trust_level: trusted}   # equality on payload fields
    action: {start_step: {kind: triage}}             # on the Task named by the Fact's context
  - name: on-demand
    kind: on_request
    action: {create_task: {...}}
```

```python
# core/triggers/facts.py (Requests, then Facts)
TriggerCreateRequested(app, name, spec)      -> TriggerCreated(trigger_id, app, name, origin, spec, next_fire_at)
TriggerUpdateRequested(trigger_id, spec)     -> TriggerUpdated(trigger_id, spec, next_fire_at)
TriggerRemoveRequested(trigger_id)           -> TriggerRemoved(trigger_id)
TriggerFireRequested(trigger_id, params)     -> TriggerFired  # on_request only
TriggerFired(trigger_id, due_at, late, next_fire_at, source_fact_id)
TriggerMissed(trigger_id, due_at, next_fire_at)
TriggerFailed(trigger_id, error, next_fire_at)

# core/triggers/scheduler.py
class Scheduler:                     # a subscriber (events) and a loop (schedules)
    name = "core:scheduler"
    def handle(self, db, fact) -> None            # event Triggers, in the Fact's transaction
    def tick(self, db, now) -> int                # schedule Triggers; returns how many fired
    async def run(self) -> None                   # tick, sleep Config.trigger_tick_seconds

# core/triggers/sync.py
def sync(db, router, manifest, now) -> None       # called by build_services after install
```

`triggers` columns: `id` (the creating Fact's id), `app`, `name`, `kind`, `fact_type` (event only, indexed), `spec` (JSON, the validated spec), `origin` (`manifest` or `request`), `next_fire_at` (schedule only), `last_fired_at`; unique on (`app`, `name`). Projections only: the Facts above are the sole writers. Config gains `trigger_tick_seconds` (default 30) and `trigger_grace_seconds` (default 120).

**Decisions**

**Rows in `core.db`, written by Facts, synced from the manifest at install.** The manifest stays the home of what an app declares; the rows are the live state (next fire time, last fired) and also hold Triggers made by Request, so the table, not the manifest, is what the Scheduler reads. Sync runs through the route (principal `core:registry`) so creation is a Request and a Fact like everything else. A row's `origin` says which it is: the manifest sync updates or removes only `manifest` rows, and a Request cannot remove a `manifest` row (only a manifest change does, or `core:registry`). Rejected: the Scheduler reading manifests directly (no state, no Request-created Triggers), and writing rows outside the route (Invariant: one route).

**Interval and daily-at schedules only; no cron.** The needs are "every N minutes" and a daily time (the morning brief, periodic reviews). Cron would add a dependency and a grammar nobody uses yet. A pure `next_after(spec, instant)` is the only place that knows the forms, so cron can be added there. Slots are anchored (`due + k × interval`), so a late firing does not drift the schedule. A new Trigger's first slot is one interval (or the next daily time) after creation, so installing never fires at once.

**Missed-fire rule for schedules; event Triggers catch up by cursor.** A schedule firing is *late* when `now - due_at` exceeds the grace. A late one follows the Trigger's `missed` rule: `run_once` fires once however many slots passed, `skip` appends `TriggerMissed` and moves to the next future slot. An on-time one fires normally. Event Triggers have no rule: the Scheduler's cursor resumes after a restart, so each matching Fact fires exactly once, late or not; collapsing a backlog into one firing would need a rule per kind of Fact and none is needed now. This narrows the architecture's "each Trigger declares a missed-fire rule" to schedules, and §9 is edited to say so.

**A firing is recorded and acted on together, and a failing action does not stop the Scheduler.** `TriggerFired` and its action Request commit in one transaction. The action runs in a savepoint: if the Request is denied, invalid or raises, the savepoint rolls back and `TriggerFailed` is recorded instead, still advancing `next_fire_at`. Without this an event Trigger whose action fails would stop the subscriber at that Fact (the runner's rule) and a schedule Trigger would retry every tick forever. A held Request (gate at always-ask) is a successful firing: the Request waits for the owner as any other.

**Action: create a Task or start a Step, as `core:scheduler`.** `create_task` submits `TaskCreateRequested` (Project-less, app from the context, so it uses the Task-without-Project path, Task 6 shows and creates them in the UI). `start_step` submits `StepStartRequested` on the Task and Project in the context of the Fact that fired it, so it is valid only for event Triggers; a Fact without a Task fails the firing (`TriggerFailed`). `title` and `description` are `string.Template` text (`$name`) filled from the matched Fact's payload and `date` for schedules, or from `params` for on-request. Missing names fail the firing. `$`-templates, not `str.format`, so no attribute or index access reaches the values. The Scheduler's scope is exactly `TaskCreateRequested` and `StepStartRequested`; it can do nothing else.

**No chains by Trigger.** An event Trigger ignores Facts whose principal is `core:scheduler`, so a Trigger on `TaskCreated` cannot fire on the Task another Trigger made and loop. Work arising from a Trigger's Task reaches other Triggers through its later Facts (Steps, outcomes), which carry other principals.

**Paused apps do not fire.** Event Facts that arrive while an app is not `live` are not fired for later; schedule slots that pass while paused are late on resume and follow `missed`. This is the architecture's "Paused stops an app's Triggers", with the meaning of resume decided by the same rule as downtime.

**Triggers are not the sweep.** `SweepSchedule` reads channels on a Core schedule, not for an app, and Task 5 and 11 change it. Moving it onto a Trigger is not done here; it would put a platform-app manifest in the way of Task 5.

**Failure and edge behaviour**
- A manifest Trigger that is invalid (unknown Task type or Step kind, `start_step` on a schedule, both or neither of `every_minutes` and `daily_at`, duplicate names, a `fact` not a registered Fact type, a bad `tz`) is rejected at load; Core does not start, as with other manifest errors.
- A `TriggerCreateRequested` that fails the same checks is denied by its validator. A `manager:<app>` principal may create and fire Triggers only for its own app; the owner for any.
- Two ticks, or a tick racing a restart: `next_fire_at` moves in the same transaction as `TriggerFired`, and the update is conditional on the row still being due, so a slot fires once.
- A clock that jumps back does nothing until the time catches up; one that jumps forward is a late firing handled by the rule.
- `TriggerFireRequested` on a schedule or event Trigger is denied; on a paused app's Trigger it is denied.
- Trigger removal while a firing is in the same transaction is serialised by SQLite's write lock; a firing of a row that vanished is skipped.

**Out of scope.** Cron, cancelling or editing a Trigger in the client UI, a Triggers view, Monitoring's "trigger gone quiet" measure (the Facts it needs are recorded here), the agent Manager's Triggers (Development Task 10), moving the sweep onto a Trigger, per-Trigger gates, rules for event backlogs.

**Open questions, assumed.** (1) The principal is `core:scheduler`, with `core:registry` for the sync. (2) Event Triggers' `where` is equality on top-level payload fields only. (3) Development's Task 10 can run its Manager Session as a Step on a Task, so `start_step` suits it; if it needs a Step on no Task, that is a change to the action, not the table. (4) An item's body is not templated into a Task by default; Task 7's trust tracking decides how material from untrusted Sources reaches a Task.

### Plan

Test-first throughout; each step depends on earlier ones. The pure parts (spec, `next_after`) come first, the Request route next, the Scheduler last, and Core's wiring after it works alone.

1. **Read first, change nothing.** `core/registry/loader.py` (`install`), `core/wiring.py` (`build_services`, `build_core`, `run_core`), `core/work/handlers.py` (`make_create_task`, `make_task_create_check`, `make_step_start_check`: how a Request with no Project takes its app from the context), `core/history/subscribers.py` and `core/db.py` (transactions: confirm `Session.begin_nested()` works on the engine with its SQLite settings), `core/sources/schedule.py` (the loop pattern), the latest `migrations/versions` file. If savepoints do not work as the Design assumes, record the smallest change in the section's As built and use validate-then-submit with the failure recorded in a second transaction instead, as the broker does.
2. **Spec and manifest.** `core/triggers/spec.py`: pydantic models for the three kinds and two actions (`extra="forbid"`), and the pure `next_after(spec, instant)` and `due_slots`. Add `triggers: list[TriggerSpec] = []` to `Manifest` and its cross-checks (Task type exists, Step kind in some type's `steps`, `start_step` only on event, unique names). Tests first, `tests/triggers/test_spec.py` and `tests/registry/test_manifest.py`: each invalid form above is rejected; `next_after` for intervals and daily-at across midnight and a DST change in a named zone; the real manifests for `development` and `noticeboard` still load; an anchored slot does not drift.
3. **Facts, table, projectors, migration.** `core/triggers/facts.py`, `models.py` (`TriggerRow`, projectors, one writer per Fact), migration `0002_triggers.py`, and `core.triggers.models` in `core/schema.py`. Tests first: each Fact updates the row as the table above says, and `test_db`'s migration-matches-models check passes.
4. **Requests and scope.** `core/triggers/handlers.py` and `register.py`: handlers for the four Requests with validators (spec valid, app installed, a `manager:<app>` principal only for its app, `on_request` only for fire, `request` origin only for removal by owner or Manager), and `SCOPE` entries: `TriggerCreateRequested` and `TriggerRemoveRequested` for owner, `manager:*` and `core:registry`; `TriggerUpdateRequested` for `core:registry`; `TriggerFireRequested` for owner and `manager:*`; `StepStartRequested` and `TaskCreateRequested` gain `core:scheduler`. The Scheduler's shared `fire(db, router, trigger, source_fact, now)` lives in `core/triggers/fire.py`, used by Requests here and by the Scheduler in step 6. Tests first in `tests/triggers/test_requests.py`: scope and validation cases; `TriggerFireRequested` creates the Task with params in the title; denied on a schedule Trigger; `assert_complete` passes.
5. **Manifest sync.** `core/triggers/sync.py`: for each manifest Trigger, create if absent, update if the stored spec differs (keeping `last_fired_at`; `next_fire_at` recomputed only if the schedule changed), remove `manifest` rows no longer declared. `build_services` calls it after `install`, in the same transaction, with the current time. Tests first in `tests/triggers/test_sync.py`: create, no-op on a second run (no new Facts), update, remove, `request`-origin rows untouched, and a restart keeps `next_fire_at`.
6. **Scheduler.** `core/triggers/scheduler.py`: `tick(db, now)` selects due rows of live apps and fires, skips (`TriggerMissed`) or records `TriggerFailed` per the Design; `handle(db, fact)` matches event rows by `fact_type` and `where`, ignores `core:scheduler` Facts and non-live apps. The fire runs in a savepoint and `next_fire_at` moves with an update conditional on the row still being due. Tests first in `tests/triggers/test_scheduler.py` with an explicit `now`: on time fires once and moves the slot; a second tick does not refire; late with `run_once` fires once for several missed slots; late with `skip` records `TriggerMissed` and fires nothing; a denied action leaves `TriggerFailed` and an unchanged world; a paused app does not fire and fires late on resume per rule; event match and non-match on `where`; an `ItemArrived` on a trusted channel creates a Task (the roadmap's acceptance); a Trigger on `TaskCreated` does not fire on the Scheduler's own Task; an event Trigger's Fact backlog fires each once after catch-up; `start_step` without a Task in the Fact fails visibly.
7. **Wiring.** Add `Config.trigger_tick_seconds` and `trigger_grace_seconds`. In `build_core`, add `Scheduler` beside `work.Sequencer` in the subscribers, and give `Core` a `triggers` field; `run_core` runs `Scheduler.run()` in its task group. Tests first in `tests/test_wiring.py` and `tests/test_config.py`: the Scheduler is registered, and a loop failure ends `run_core` as the others do. Add a fixture app with one Trigger of each kind and one end-to-end test in `tests/e2e/`: install, a schedule fires on a stepped clock, an event fires, an on-request fires, then restart Core on the same database and see no duplicates and no rebuilt Facts. `test_core_is_domain_free` must pass unmodified: the Scheduler names no Task type, Step kind or Fact type.
8. **Docs.** `context/platform-architecture.md`: §9 "held in `core.db` and rebuilt at startup" becomes "held as rows, created from manifests at install and by Request, and fired by the Scheduler"; add the missed-fire rule for schedules and cursor catch-up for events; remove "Triggers are not held as data" from §24; list the Trigger Facts in §5 if Facts are listed there; the manifest line in §260 mentions `triggers`. Do not change the specification.
9. **Verify.** Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset. Check each "Must be true" bullet against a test: the manifest and Request routes (steps 2, 4, 5), three kinds (6, 7), the route and scope (4), missed-fire rules (6), once-only recording (6, 7), paused (6).

### As built

Built as designed, with one addition: an event Trigger also ignores a Fact whose causing Request came from `core:scheduler` (not only Facts with that principal), because the Facts a handler appends for a Scheduler Request carry the handler's principal and would otherwise let a Trigger on `TaskCreated` fire on the Task another Trigger made. The e2e test fires the slot of the latest-created schedule Trigger, as install stamps each Trigger's first slot from its own clock reading. `platform/check` passes except five tests that fail the same on `main` in this environment: four Development e2e tests whose validate Steps fail, and `test_the_pinned_extensions_are_installed` (the `pi-subagents` extension is not installed).

## Task 5: Reader contract and trust assignment (GitHub reader first)

### Design

**Goal.** Make the Sources reader contract the written, tested boundary that every reader meets, with trust assigned from Policy's one list, and give Policy the per-app trust thresholds the reaction check (Task 7, Task 11) will read. This is roadmap Task 10 and platform-architecture §8. GitHub is the proving reader (owner decision); the email reader is Task 12 and is not built here.

**Must be true when done**
- A reader reports items carrying an originator and a verified flag, and nothing about trust. Sources alone assigns each item's trust level from Policy's single originator list (unverified or unlisted is Unknown), stores the item and records `ItemArrived`.
- The GitHub reader meets the contract with no change in behaviour: the same items, the same trust levels, the same Facts as today, and its existing tests pass unchanged apart from import paths.
- The originator list and the `TrustLevel` type belong to Policy; Sources asks Policy and holds no list of its own.
- Policy holds, per app and optionally per Task type, the lowest trust level a reaction may rest on without the owner. Installing an app seeds it from the manifest; absent a declaration it is the strictest, Internal ("an app is never born trusted"). Nothing reads it for a decision yet.
- An item that breaks the contract (empty originator or empty id) is dropped and reported as a sweep error; it does not stop the other items. Two channels may use the same `external_id` without one hiding the other.

**Current state.** Most of the contract already exists, which shapes this Task. `core/sources/readers` has `RawItem` (originator and verified, no trust), `ItemBatch`, `ReadResult` and the `Reader` protocol; `sweep.record_items` assigns trust and appends `ItemArrived`; `development.github_reader.GitHubReader` is already a `Reader`. What is missing is: the originator list (`OriginatorRow`, `trust_level`, `seed_owner`) and `TrustLevel` sit in `sources`, not in Policy as §8 says; Policy has no thresholds; the contract is unenforced (a reader's malformed item is stored as it is); and item de-duplication and the unique index use `external_id` alone, so a second channel's ids could collide with GitHub's.

**The result**

```mermaid
flowchart LR
  G["GitHub reader<br/>(Development)"] -- "RawItem: originator, verified<br/>no trust" --> S["Sources<br/>read_all: contract check"]
  S -- "originator, verified, channel" --> P[("Policy<br/>originators list")]
  P -- "trust level" --> S
  S -- "ItemArrived (channel, trust_level, ...)" --> L["Fact log, items table"]
  M["manifest.yaml<br/>trust_threshold"] -- "install: seed" --> T[("Policy<br/>trust_thresholds")]
  T -. "read by Tasks 7 and 11" .-> X["reaction check (later)"]
```

What is new: `core/policy/trust.py` (the list, `trust_level`, `seed_owner`, thresholds, `TrustLevel`), a `trust_thresholds` table, a contract check in `read_all`, a `trust_threshold` manifest field and an alembic migration. What moves: `OriginatorRow`, `trust_level`, `seed_owner` and `TrustLevel` from `sources` to `policy`; the `originators` table keeps its name and shape, so no data moves. What stays: `RawItem`, `ItemBatch`, `ReadResult`, `Reader`, the sweep, its schedule and health, `ItemArrived`'s payload, the GitHub reader and its Tool.

**Key interfaces**

```python
# core/policy/trust.py
type TrustLevel = Literal["internal", "trusted", "unknown"]
def trust_level(db, channel, originator, *, verified) -> TrustLevel   # moved, unchanged
def seed_owner(db, login) -> None                                      # moved, unchanged
def meets(level: TrustLevel, threshold: TrustLevel) -> bool            # internal > trusted > unknown
def seed_thresholds(db, app, default, by_task_type) -> None            # missing rows only
def threshold(db, app, task_type=None) -> TrustLevel                   # task type row, else app row

# core/policy/models.py
class TrustThresholdRow:   # app, task_type ("" = the app's default), level; primary key (app, task_type)
```

```yaml
# manifest.yaml, optional; both default to internal
trust_threshold: trusted           # the app's default
task_types:
  review: {trust_threshold: internal, ...}   # per Task type, where needed
```

**Decisions**

**The originator list moves to Policy; Sources calls it.** §8 puts "how far each originator is trusted" in Policy and Sources assigns from it. Sources depending on Policy is the permitted direction (Sources already uses Policy's scope through the route). The table is unchanged, so the move is code only. Rejected: leaving it in `sources` and describing it as Policy's (the vocabulary then lies, and Task 11's "trust this sender" Request would live in the wrong component).

**Thresholds are rows in Policy, seeded from the manifest at install, like autonomy.** The specification lists content-trust posture among Policy defaults; the manifest is where an app states defaults. Seeding inserts missing rows only, so a later owner change survives a manifest edit (the same rule as `policy.seed`). The default is Internal, the strictest level: a new app reacts to nothing from outside without asking. Rejected: a column on `autonomy` (a threshold is not a gate), and a threshold per gate (§24 lists that as a future option; per app and Task type is what §8 asks for).

**Changing a threshold or an originator by Request is not built here.** Only seeding exists. The Request that grants trust is Task 11's ("approve and trust this sender"), and a settings view is out of scope. The invariant that only the owner raises trust holds trivially: nothing but `seed_owner` and install writes these tables.

**The contract is enforced by Sources, not trusted to readers.** `read_all` drops an item with an empty originator or id and records an error naming the channel, as it already does for a reader that raises. An unverifiable originator is still allowed: the reader sets `verified=False` and the item is Unknown. Rejected: making `RawItem` raise (a reader's whole read would fail for one bad item, against the existing per-part retry).

**Items are de-duplicated by (channel, `external_id`).** The email reader will bring ids of its own; a global key lets one channel suppress another's item. The contract states ids are unique within a channel and stable across reads. The migration replaces the unique constraint on `external_id` with one on (`channel`, `external_id`) (SQLite batch mode); existing rows satisfy it.

**GitHub stays where it is.** The reader remains in Development (a channel only one app cares about lives in the app, §8). It already meets the contract, so the change to it is none or imports only; a contract test now runs on it.

**Failure and edge behaviour**
- A reader that raises, or a part of one that fails, behaves as today (error recorded, retried next sweep).
- An item whose originator is listed but `verified` is false is Unknown (unchanged).
- A manifest `trust_threshold` that is not a level is rejected at load, as other manifest errors; an app with a threshold for a Task type it does not declare is rejected.
- Re-installing leaves existing threshold rows alone; a new Task type's override gets its row.
- A forward or attachment taking its sender's trust (§8) is the email reader's job (Task 12): it reports the verified sender as originator. The contract needs nothing more.

**Out of scope.** The email reader; the reaction check and any use of thresholds in a decision; Requests to grant trust or set a threshold; the broker's tracking of trust (Task 7); a check that a reader's channel appears in its app's `consumed.channels`; moving the readers' protocol out of `core.sources`.

**Open questions, assumed.** (1) The default threshold is Internal, not Trusted. (2) Thresholds are plain rows set at install, not Facts, matching `autonomy`. (3) `RawItem` stays one flat dataclass; email's extra fields (subject, attachments) are folded into `body` by that reader until Task 12 shows what the contract needs.

### Plan

Test-first throughout. Move the code first with the suite green, then add what is new.

1. **Read first, change nothing.** `core/sources/{trust,sweep,models,facts,__init__}.py`, `core/policy/{autonomy,models,__init__}.py`, `core/registry/{manifest,loader}.py`, `core/schema.py`, `migrations/versions/0001_core.py` and `0002_triggers.py`, the tests under `tests/sources`, `tests/policy` and `apps/development/tests/test_github_reader.py`. Find every import of `OriginatorRow`, `trust_level`, `seed_owner` and `TrustLevel` (including `core.history` payload types and `tests/triggers_support.py`).
2. **Move the list to Policy.** Create `core/policy/trust.py` with `TrustLevel`, `trust_level` and `seed_owner`; move `OriginatorRow` into `core/policy/models.py`; export them from `core.policy`; make `core.sources` import them from Policy and drop its own copies and re-exports; update `wiring.py` and the tests' imports. Move `tests/sources/test_trust.py` to `tests/policy/test_trust.py`. No behaviour change: the full suite passes before anything new is added. Confirm `core.policy` does not import `core.sources` and `test_core_is_domain_free` still passes.
3. **Contract check.** Tests first in `tests/sources/test_sweep.py`: an item with an empty originator or empty `external_id` is not recorded and its channel's error is in the result and in `sweep_health`; the other items in the batch are recorded; two channels with the same `external_id` both arrive; a repeat of the same (channel, id) is still skipped. Then change `read_all` (the check) and `record_items` (the known-item lookup by channel and id) to pass.
4. **Migration for the item key.** Alembic `0003_sources_trust.py`: replace the unique constraint on `items.external_id` with one on (`channel`, `external_id`), and in the same revision create `trust_thresholds` (step 5). Update `ItemRow`'s `__table_args__` and add `TrustThresholdRow` so `core.schema` and the migration-matches-models test in `tests/test_db.py` pass; a test upgrades a database holding an item row and checks it survives.
5. **Thresholds.** Tests first in `tests/policy/test_trust.py`: `meets` orders internal above trusted above unknown; `seed_thresholds` inserts the app row and the Task-type rows, leaves existing rows alone on a second run, and defaults to Internal; `threshold` returns the Task type's row, else the app's. Add `TrustThresholdRow`, `seed_thresholds`, `threshold` and `meets` to `core/policy/trust.py`.
6. **Manifest and install.** Tests first in `tests/registry/test_manifest.py` and `test_loader.py`: `trust_threshold` on the manifest and on a Task type parse, default to Internal, and a bad level is rejected; install seeds the rows, and a re-install after the owner changes a row keeps it. Add the fields (`TrustLevel` from Policy, `Field` default) and have `install` call `policy.seed_thresholds`. Leave Development's and the noticeboard's manifests without the field (strictest by default) unless a test shows they need it.
7. **GitHub on the contract.** Add a reusable contract check in `tests/reader_support.py`: given a reader, a database and services, assert that every `RawItem` has a non-empty originator and id, ids are unique within the read, and the result carries no trust. Run it against `GitHubReader` using the existing fake GitHub tool in `apps/development/tests`, and against the sweep's stub reader. Confirm the existing GitHub reader and sweep tests pass unchanged, which is the no-behaviour-change evidence; change `GitHubReader` only if the check finds a real fault.
8. **Docs.** `context/platform-architecture.md`: §8's "Two settings in Policy" names the list and the thresholds as rows seeded from the manifest, and says items are keyed by channel and id; the §24 "Polling; GitHub the only Source" entry says GitHub now meets the reader contract and the email reader is pending. Update the module docstring of `core/sources/__init__.py` (the list is Policy's). Do not change the specification.
9. **Verify.** Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset. Check each "Must be true" bullet against a test: contract and Sources-only trust (3, 7), GitHub unchanged (7), list in Policy (2), thresholds seeded (5, 6), dropped bad items and channel-scoped ids (3, 4).

### As built

Built as designed. Departures and details:

- **`TrustLevel` and the originator list live in `core/policy/trust.py`; the row classes are in `core/policy/models.py`.** `OriginatorRow` and `TrustThresholdRow` hold their level as `Mapped[str]` (as `AutonomyRow` does) rather than `TrustLevel`, because `trust.py` imports the models and the type must not be imported back. `trust_level` and `threshold` cast the stored string.
- **The `items` migration rebuilds the table by hand** (rename, create, copy, drop) in `0003_sources_trust.py`, because SQLite reflects the unnamed unique constraint on `external_id` with no name to drop in batch mode. A `test_db` test upgrades a database holding an item and checks the row survives and the key is per channel. The test that names the pre-upgrade backup now expects `0003_sources_trust`.
- **`trust_threshold` on a Task type is optional** (`None` means the app's), so an override for an undeclared Task type cannot be written: it sits inside `task_types`. No separate check was needed.
- **A contract error names the channel and the missing field**, one error per dropped item, in the sweep's errors and so in `sweep_health`.
- **The contract check is `assert_meets_reader_contract` in `tests/reader_support.py`**, run on the sweep's stub reader and on `GitHubReader`. It found nothing; `GitHubReader` and its existing tests are unchanged.
- Development's and the noticeboard's manifests declare no threshold, so both seed Internal.

## Task 6: Tasks without Projects, shown and creatable

### Design

**Goal.** The owner can see Tasks that belong to no Project, and can create one, from the Inbox or from an Open Session's capture, as a Request to the app that owns the work. This is roadmap Task 15 and closes the architecture's §24 line "Tasks without Projects are not yet usable". Redesigning the client is out of scope: this adds to the Tasks page and the Note detail as they are.

**Must be true when done**
- The Tasks page shows each Task's Project, or "No Project", and can narrow the list to Tasks with none.
- The owner creates a Task by `POST /api/tasks` with `app`, `task_type`, `title` and `description`. The route submits `TaskCreateRequested(project_id=None, ...)` as `owner` with context `app` set to the owning app. The reply is the new `TaskDetailOut`.
- Policy's scope lets `owner` make `TaskCreateRequested`. Every other principal's entry is unchanged.
- A task type its app does not declare, or an unknown app, is refused with a 400, and no Task is created.
- A Note's detail has a "Make a Task" action that opens the create form filled from the Note (its app, title and body). The Tasks page has the same form, empty. Creating from a Note does not answer or clear the Note.
- A Task made this way is sequenced like any other: its first Step starts under the manifest, and it appears in the list and at `#/tasks/<id>`.
- An Open Session's capture reaches the same route and Request. No capture screen exists yet, so none is built here; the route is the capture's path.

**Current state.** Core's route already accepts it: `TaskCreateRequested.project_id` is optional, `make_create_task` takes the app from the Request's context, checks the type and gives the Task no position, and a closing Task with no Project is refused. What stops it being usable is that no one may make the Request (scope names only Managers, Sessions and `core:scheduler`), the client has no route to create a Task, `AppOut` does not say which task types an app has, and the Tasks page does not say which Tasks have no Project. Development's own rule that its Tasks need a Project is Development's Task 5 and is not touched here.

**The result**

```mermaid
flowchart LR
  N["Note detail:<br/>Make a Task"] --> F["Create Task form<br/>app, type, title, description"]
  T["Tasks page:<br/>New Task"] --> F
  C["Open Session capture"] -. "same route" .-> P
  F -- "POST /api/tasks" --> P["client route"]
  P -- "TaskCreateRequested<br/>project_id None, app in context<br/>as owner" --> R["Router + Policy"]
  R --> H["make_create_task<br/>(checks type, no position)"]
  H --> TC["TaskCreated"] --> S["Sequencer starts first Step"]
  TC --> L["Tasks page lists it:<br/>No Project"]
```

What is new: `owner` in the scope entry, `task_types` on `AppOut`, `CreateTaskIn` and the `POST /api/tasks` route, a `CreateTask` form component, a Project column and a no-Project filter on the Tasks page, and a "Make a Task" button on `NoteDetail`. What stays: the handler, the Fact shapes, the sequencer, the Note and Project flows.

**Key interfaces**
- `POST /api/tasks` body `CreateTaskIn {app: str, task_type: str, title: str, description: str = ""}`; returns `TaskDetailOut`. Errors: 400 for an unknown app, a type the app does not declare or an empty title. Policy and Router errors map as in the other routes.
- `AppOut.task_types: list[str]`, from the app's manifest `task_types` keys.
- Client: `CreateTask({initial?, onClose})` beside `RaiseNote`, with `app` and `task_type` selects fed by `/api/apps`; it lands on `#/tasks/<id>` after creating. The generated `api.ts` is regenerated from the OpenAPI schema.

**Decided**
- **Owner as principal with the app in context, not a new Request type.** The platform has one Request for creating a Task and one handler that already serves the no-Project case; a second type would duplicate the type check and the sequencing. The cost is that `owner` joins that scope entry, which the owner could already reach through Notes and Manager actions.
- **The app is chosen by the owner, not inferred.** A Task with no Project has no Project to take its app from. From a Note the app defaults to the Note's app. The front door does no work, so apps with no task types are not offered.
- **"Make a Task" leaves the Note alone.** The Note's own answer path and its Manager decide when it clears; one action does one thing.

**Flagged:** no Open Session capture UI exists, so that half of the roadmap line is met by the route alone. Development's `build` and `project_review` types are offered as they are; whether a Project-less `build` Task has a repository to work in is for Development's Task 5.

**Edge cases**

| Case | Behaviour |
|---|---|
| Unknown app, or a type the app does not declare | 400, no Fact beyond the refused Request |
| Blank title | 400 from the route; no Request |
| App with no task types (the noticeboard) | Not in the form's app list; the route refuses it as above |
| Two creates in quick succession | Two Tasks; no de-duplication |
| Task with no Project in the list's "No Project" filter, then abandoned | Hidden with the other finished Tasks unless "Show done and abandoned" is on |

### Plan

Each step is test first, and the check (`platform/check`) passes at the end of each.

1. **Scope.** Add `owner` to `TaskCreateRequested` in `core/policy/scope.py`. Test in `tests/policy`: `owner` is in scope; a Session without the wildcard entry and an unknown principal are not, as before.
2. **App task types.** Add `task_types` to `AppOut` and fill it in `queries.apps`. Test in `tests/client/test_api.py`: `/api/apps` lists development's `build` and `project_review` and the noticeboard's empty list.
3. **Create route.** Add `CreateTaskIn` and `POST /api/tasks` in `core/client/app.py`, returning `queries.task_detail`. Validate the app, the type and a non-blank title first, so refusals are 400 and write nothing. Tests in `test_api.py`: a Task is created with `project_id` None, no position and the right app; it shows in `GET /api/tasks`; its first Step is started; bad app, bad type and blank title are 400 with no `TaskCreateRequested` Fact; the Request's principal is `owner`.
4. **End to end.** Extend `tests/e2e/test_paths.py` with one path: create a Project-less Task through the route and see it sequenced to its first Step.
5. **Regenerate `api.ts`** from the OpenAPI schema, as the UI's existing script does, and commit it.
6. **Tasks page.** Add a Project column ("No Project" when `project_id` is null) and a "No Project" chip filter. Vitest: the filter keeps only Project-less Tasks, and the column text for each.
7. **Create form.** Add `CreateTask`, a "New Task" button on the Tasks page and a "Make a Task" button on `NoteDetail` that passes the Note's app, title and body. Vitest, as `RaiseNote.test.tsx`: the form posts the right body, shows an API error, defaults the app from a Note, offers only apps with task types, and navigates to the Task.
8. **Architecture note.** In `context/platform-architecture.md` §24, replace "Tasks without Projects are not yet usable" with a one-line statement that the owner creates them from the client and sees them in the Tasks page. Leave the rest of §24 for the Project's cleanup Task.

### As built

Built as planned, with these departures.

- **Sequencing.** The design said a Project-less Task's first Step starts under the manifest. It does not for Development: its Manager starts a Task's first Step only through the Project's `pump`, so a Project-less `build` Task is created, listed and shown, and waits with no Step. That is Development's Task 5. The end-to-end test asserts the Task is created and listed and has no Step, not that one starts; the architecture note (§24) says it waits.
- **Tests.** The client has no DOM test environment, so the form's behaviour is tested through its pure helpers (`offeredApps`, `defaultChoice`, `taskBody`) and the rendered markup of `CreateTaskForm`; landing on `#/tasks/<id>` is not covered by a unit test.
- **Fixture.** The Playwright fixture for `/api/apps` gained `task_types`, as the generated type now requires it.


## Task 7: Trust tracking in the broker

### Design

**Goal.** The broker records the lowest trust level among the items a Session has read, and stamps it on every Request the Session publishes, creates or stages. This is roadmap Task 3 and the first half of platform-architecture §8's "the check is made when material becomes a reaction". The tracking is the broker's, never the agent's. The threshold check, the hold and the Note are Task 11 (the reaction check), so after this Task the stamp is recorded and nothing yet decides on it.

**Must be true when done**
- A Session that has read no item, or only Internal items, has the level Internal; reading a Trusted item lowers it to Trusted, and an Unknown item to Unknown. It never rises within a Session.
- A Session's reading is what the broker saw it fetch: the `ItemArrived` Facts `read_history` returns to it, at each item's own `trust_level`. An `ItemArrived` whose level is missing or not a level counts as Unknown.
- Each `DomainRequestPublishRequested`, `TaskCreateRequested` made by a Session, and `DeliverableStageRequested` carries `source_trust`: the Session's level at the moment of the call, set by the broker. Nothing the agent sends can set or change it; a Tool's arguments still refuse unknown names.
- Requests from anyone else (owner, Manager, Core) carry `source_trust` None, meaning no Session read behind them.
- A held Request keeps its stamp, so approving it later does not re-derive it.
- The level survives a Core restart and is auditable: every lowering is a Fact.
- With `broker_enabled` off nothing changes.

**Constraints.** Trust is assigned by Sources and only read here (Invariant 4; §8 "Trust is assigned by Sources, never by readers or agents"). Core stays domain-free (`test_core_is_domain_free`). The broker writes no table itself; History is the store. Nothing here changes a Policy decision.

**Current state.** The broker serves four Tools and records `ToolCalled`. `read_history` already returns `ItemArrived` Facts of the Session's app, with `trust_level` in the payload, but forgets what it returned. `Request` has no field for source trust, though §5 says a Request carries it. `Policy.decide` takes no trust. `BrokerSession` is immutable and holds no reading.

**The result**

```mermaid
flowchart LR
  S["Session"] -- "read_history" --> T["Tool: select Facts"]
  T -- "ItemArrived rows returned" --> N["trust.note_read"]
  N -- "lower than now?" --> F[("SessionTrustLowered Fact<br/>session, level, item")]
  S -- "create_task / publish / stage" --> U["Tool builds Request"]
  F -- "session_trust: lowest so far" --> U
  U -- "source_trust = level" --> R["Router.submit<br/>(stamp is in the Request Fact)"]
  R -. "read by Task 11" .-> C["reaction check (later)"]
```

```mermaid
sequenceDiagram
  participant S as Session
  participant B as Broker
  participant D as History
  S->>B: read_history (returns an Unknown item)
  B->>D: SessionTrustLowered(unknown, item 42) + ToolCalled(ok)
  S->>B: create_task
  B->>D: TaskCreateRequested(source_trust=unknown) via Router
```

What is new: `source_trust` on `Request`, a `SessionTrustLowered` Fact, `core/broker/trust.py` (the level of a Session, noting a read), `lowest` in `core/policy/trust.py`, and the Tools' use of both. What stays: the wire format, the Tool list and arguments, Policy's decision, Sources, the host Session path.

**Key interfaces**

```python
# core/route/requests.py
class Request(FactPayload, abstract=True):
    source_trust: TrustLevel | None = None   # set by the broker; None = no Session read behind it

# core/policy/trust.py
def lowest(a: TrustLevel, b: TrustLevel) -> TrustLevel

# core/broker/facts.py
class SessionTrustLowered(FactPayload):
    session_id: int
    level: TrustLevel         # the new, lower level
    previous: TrustLevel
    item_id: int              # the ItemArrived Fact that caused it

# core/broker/trust.py
def session_trust(db, session_id) -> TrustLevel                    # Internal if never lowered
def note_read(db, session, item_id, level) -> None                 # appends the Fact only if lower
```

**Decisions**

**What "read" means: Facts returned by `read_history`.** That is the one way an item reaches a Session through the broker today, and the broker sees it. Rejected: guessing from the Session's prompt or workspace, which the broker cannot see. Later readers (the `github` Tool, the sweep Tool) call `note_read` too; the function is the one place a reading is recorded, so they need no new mechanism. Items the Manager puts in a Step's input (such as pull-request comments) are not yet counted; see Flagged.

**The level is held in History, not in memory.** `SessionTrustLowered` is appended in the same transaction as the read, and `session_trust` finds the Session's latest such Fact (the levels only fall, so the latest is the lowest). Chosen for restart safety and audit, and because it needs no new table or projection. Cost: one indexed query per stamped call. Rejected: an in-memory field on `BrokerSession` (frozen, lost on restart, invisible to the owner) and a projection table (a second copy of what the Facts already say).

**The stamp is a field on `Request`, set only by the Tools.** §5 says a Request carries its source trust, and Task 11's check will read it generically in the Router and Policy, so it belongs on the base. The Tools build the Request and set it; their argument models refuse extra names, so the agent cannot pass one. Rejected: a column on `facts` (migration on the append-only table for one field) and a field on `FactContext` (it describes who and what, not what the content rests on).

**Nothing read is Internal.** The lowest of an empty set is the top of the order, so a Session that read nothing from outside is stamped Internal and will pass any threshold. Rejected: starting at Unknown, which would hold every reaction of every Session that read no outside material and make the threshold meaningless.

**A Tool returns only what the Session may read, and only that counts.** An item filtered out by `may_read_history` was never shown to the Session and does not lower its level.

**Unreadable levels fail closed.** An `ItemArrived` payload without a valid `trust_level` is counted as Unknown.

**No propagation beyond the Request.** A Task or Deliverable that results from a reaction is not itself marked; §8 says the apps that answer act on structured content under their own Policy. A later Session on the same Task starts at Internal again. A Session's own `TaskCreated` description is not "read material".

**Failure and edge behaviour**
- Reading the same item twice, or a less trusted one after a more trusted one, appends nothing when the level does not fall.
- A call that is denied or fails rolls back with its transaction, including a `SessionTrustLowered` from the same call. A failed `read_history` returned nothing to the Session, so nothing is lost. The ToolCall's second transaction does not need the trust Fact.
- A Request denied or held keeps its stamp in the Request Fact.
- A Session whose rows are missing cannot connect (as today), so there is no unknown-Session case.
- Old `Request` Facts have no `source_trust`; the field defaults to None, so history still loads.

**Out of scope.** The threshold comparison, the held Request and its Note (Task 11); counting items in Step input, or items read through the not-yet-existing `github` and sweep Tools (the call to `note_read` is what they will use, Tasks 11 and 14); trust of other Facts; any change to Sources, Policy's decision or the originator list.

**Flagged.** The Manager hands a Session items in its Step input, for example review comments from GitHub, and the broker cannot see them. Until Task 14 routes that reading through a Tool, a Development Session's stamp understates what it has seen. This is acceptable only because nothing decides on the stamp until Task 11; Task 11 must not turn the check on for an app before its Sessions' reading goes through the broker. The plan's docs step records it in the architecture's §24.

**Open questions, assumed.** (1) `SessionTrustLowered` holds one item per Fact: the item that lowered it, not every item read. (2) `source_trust` is on the base `Request`, not only on the three Tools' Requests, so Task 11 needs no second change. (3) Nothing read means Internal.

### Plan

Each step is test first, in `tests/broker/` unless said otherwise, and the check passes at the end of each.

1. **Read first, change nothing.** `core/route/requests.py`, `core/policy/trust.py`, `core/broker/{tools,dispatch,facts,session}.py`, `tests/broker/test_tools.py` and its fixtures, `tests/policy/test_trust.py`, `tests/sources/` (how a test appends `ItemArrived`). Search the tests for exact comparisons of Request payloads that a new `source_trust: None` key would change, and for any list of Fact types or of `Request` fields (docs, client rendering).
2. **`lowest`.** Test in `tests/policy/test_trust.py`: `lowest` returns the less trusted of two levels, in every pairing. Add it beside `meets`, using the same rank, and export it from `core.policy`.
3. **The stamp field.** Add `source_trust: TrustLevel | None = None` to `Request`. Test: a Request round-trips through `append` and `payload_of` with and without it, and a Fact written without the key still loads as None. Fix any exact-payload tests the step-1 search found. Confirm `core.route` importing `TrustLevel` from `core.policy` creates no cycle.
4. **Fact and level.** Add `SessionTrustLowered` to `core/broker/facts.py` and `core/broker/trust.py`. Tests in `tests/broker/test_trust.py`, on a real in-memory database with two Sessions: a never-lowered Session is Internal; `note_read` with Trusted then Unknown gives Trusted then Unknown; a less trusted read after Unknown appends nothing; the same item twice appends once; one Session's reading does not move another's; the level is read back from the Facts alone (a fresh `session_trust` call after the objects are gone).
5. **`read_history` notes what it returns.** Tests in `test_tools.py`: returning an Unknown `ItemArrived` lowers the Session to Unknown, with the item's id in the Fact; Internal items leave it Internal; an `ItemArrived` of another app, filtered out, does not lower it; an `ItemArrived` with a missing or bad `trust_level` lowers it to Unknown; a `read_history` of non-item Facts changes nothing. Change `read_history` to call `note_read` for each returned `ItemArrived`.
6. **The three Tools stamp.** Tests: after reading an Unknown item, `create_task`, `publish_domain_request` and `stage_deliverable` each leave a Request Fact with `source_trust` unknown; before any read they leave Internal; an app with its gate at always-ask has the Request held and the held Fact still carries the stamp, and approving it leaves the stamp unchanged; an argument named `source_trust` is refused as invalid; a Request submitted by `owner` through the router is stamped None. Change the Tools to set `source_trust=session_trust(...)` when they build the Request.
7. **End to end.** In `test_runner_integration.py`, using the fake pi's `broker_calls` mode: with the flag on, a Session reads History holding an Unknown `ItemArrived`, then creates a Task, and the `TaskCreateRequested` Fact has `source_trust` unknown and `SessionTrustLowered` is there; with a Session that reads no item it is Internal. Flag off is already covered by the existing test.
8. **Docs.** In `context/platform-architecture.md` §24's "Sessions on the host" line, change "does not yet track trust" to say it tracks the lowest trust of the items it returned and stamps its Requests, but nothing yet decides on the stamp (Task 11), and that items in Step input are not counted until the reading goes through the broker. Leave §5 and §8, which already describe this. Do not change the specification.
9. **Verify.** Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset. Check each "Must be true" bullet against a test: levels and fall-only (4), read means returned items and fail closed (5), the stamp on all three and not settable by the agent (6), None for others and held keeps it (6), restart-safe and audited (4), default unchanged (the existing suite, including `test_core_is_domain_free`, passes).

### As built

As planned, with these small differences:
- The level tests are in `tests/broker/test_session_trust.py` (a second `test_trust.py` clashes with `tests/policy/test_trust.py`), and the shared item helper is `tests/broker_support.py`.
- `core/broker/trust.py` also holds `level_of`, which maps a missing or invalid level to Unknown for `read_history`.
- Three tests that compared a carried Request's payload exactly (`tests/inbox/test_inbox.py`, `apps/development/tests/manager/test_mgr_notes.py`) now expect `source_trust: None`.


## Task 8: Model gateway

### Design

**Goal.** A Session reaches the model provider only through a gateway in Core, which holds the credential and records what each call used against the Session. This is roadmap Task 4. It precedes the network lock: the container (Task 13) will let a Session reach only the broker and this gateway. For the platform owner now; the Ledger and Monitoring read what it records later.

**Must be true when done**
- With `gateway_enabled` on, a Session's pi sends its model calls to the gateway and holds no provider credential: its environment and agent directory contain only a per-Session token that works nowhere else.
- Every call that returns usage leaves a `ModelUsed` Fact with the Session, model, token counts and cost, and the Session's totals are readable from its row.
- The token identifies the Session. It is made when the Session starts and dies when it ends; an unknown or ended token is refused with 401 before anything is forwarded.
- Replies stream through unchanged, and recording never delays or breaks a reply.
- With `gateway_enabled` off (the default), Core and the host Session path behave exactly as before.

**Constraints.** Core names no app or Step kind (`test_core_is_domain_free`). The credential never reaches a Fact, log line, artifact or Session file. The gateway writes no table itself; a handler does, as for the broker. Tiers and ceilings stay deferred (§20).

**Current state.** pi runs on the host with the owner's own `~/.pi/agent` login (an Anthropic OAuth login), so every Session holds the credential. pi's own `get_session_stats` gives tokens and cost, read once at the end and written to `SessionRow.tokens` and `cost_usd` by `SessionEnded`. Nothing is recorded during a Session or for a Session that dies.

**The result**

```mermaid
flowchart LR
  pi["pi in Session<br/>key = Session token"] -- "POST /v1/messages (SSE)" --> G["Gateway<br/>127.0.0.1:8766"]
  G -- "token to Session" --> T["token table (memory)"]
  G -- "real key added" --> A["Anthropic API"]
  A -- "stream" --> G -- "same bytes" --> pi
  G -. "usage seen in the stream" .-> R["Router: ModelUsageRecordRequested<br/>principal core:gateway"] --> F[("ModelUsed Fact<br/>+ Session totals")]
```

```mermaid
sequenceDiagram
  participant S as pi
  participant G as Gateway
  participant P as Provider
  participant H as Router + History
  S->>G: POST /v1/messages (x-api-key: token)
  G->>G: token -> Session, or 401
  G->>P: same body, real key
  P-->>G: SSE: message_start (input tokens) ... message_delta (output tokens)
  G-->>S: same bytes, as they arrive
  G->>H: ModelUsageRecordRequested (after the stream ends)
```

What is new: a `core/gateway/` package (token table, proxy app, usage reader, pricing, Request and Fact, handler), a `SessionRow` projection of the totals, three `Config` fields, and a runner hook that gives pi its token and agent directory. What stays: the broker, the router, Policy and the host Session path with the flag off.

**Key interfaces**

```python
# core/gateway/
class Gateway:
    def issue(self, session_id: int) -> str      # a new random token for the Session
    def revoke(self, session_id: int) -> None
    def app(self) -> Starlette                   # the proxy; one route, POST /v1/messages
    async def run(self) -> None                  # serves app() with uvicorn on gateway_port

# Request and Fact (core/gateway/facts.py)
ModelUsageRecordRequested(session_id, model, input_tokens, output_tokens,
                          cache_read_tokens, cache_write_tokens, complete: bool)
ModelUsed(session_id, model, input_tokens, output_tokens, cache_read_tokens,
          cache_write_tokens, cost_usd: float | None, complete: bool)

# Config
gateway_enabled: bool = False
gateway_port: int = 8766
gateway_credential_file: ExpandedPath | None   # the provider key, read at each call
```

`SessionRow` gains `model_calls`, `model_tokens` (all four counts added) and `model_cost_usd`, filled by the `ModelUsed` projector. Prices are a small table in `core/gateway/pricing.py` (USD per million tokens by model id and kind of token), with `Config.gateway_prices` overriding it. A model not in the table gets `cost_usd` None, never zero.

**Decisions**

**Anthropic's Messages API only, as a pass-through proxy.** The owner's default provider is Anthropic and the architecture says the gateway "forwards to the provider with the key added and streams the reply back". Rejected: translating between providers, which is the tiers work that is deferred. The proxy forwards the path, body and the headers pi needs, replaces the key and nothing else, and does not parse the request. A second provider is a second route later.

**Identity is a per-Session bearer token, not a socket.** Unlike the broker, the gateway must be reachable by pi as a URL: pi's `baseUrl` takes HTTP, and the container's network permits one host and port. The token is random, held in Core's memory only, sent by pi as its API key, and stands for no credential. If it leaks it is useful only until the Session ends, and only to spend that Session's own budget through the gateway. Rejected: a Unix socket (pi cannot dial one for `baseUrl`), and one shared key (no per-Session record).

**pi is pointed at the gateway with a per-Session agent directory.** When on, the runner writes `<workdir>/../pi-agent/models.json` with `providers.anthropic.baseUrl = http://127.0.0.1:<port>` and `apiKey = "$ROBOT_MODEL_TOKEN"`, and sets `PI_CODING_AGENT_DIR` and `ROBOT_MODEL_TOKEN` in the Session's env. A fresh directory has no `auth.json`, so the owner's OAuth login is not in reach; pi uses `models.json` only when nothing is stored. The agent directory is the only pi setting changed; `pi_args` and the model are untouched. Rejected: environment variables alone, because pi reads a base URL from configuration only.

**The credential is a provider API key in a file Core reads per call.** `gateway_credential_file` (mode 0600, checked at start; Core refuses to enable the gateway otherwise). Reading it each call means rotating the key needs no restart. Flagged: the owner's current login is a subscription OAuth login whose tokens refresh. The gateway does not refresh them; it needs a real API key, which also makes the recorded cost real money instead of notional. Without the file, enabling the gateway fails at start, loudly.

**Usage is recorded as a Request after the stream ends, from a principal `core:gateway`.** The architecture has every instruction on the route. Authorisation (a valid token) happens in the adapter before forwarding. Recording then goes through `Router.submit`, so the handler writes the Fact and the projection in one transaction, and History is the record. Rejected: one Request before the call and one after, which doubles the Facts for no decision that Policy could make here. A `core:gateway` entry in `SCOPE` allows exactly `ModelUsageRecordRequested`.

**The usage reader watches the stream and does not buffer it.** For Anthropic's SSE the reader takes the model and input and cache counts from `message_start` and the final output count from `message_delta`, as bytes pass. Bytes go to pi first. A non-streaming reply is a single JSON body with a `usage` object, read the same way. If the stream breaks, or pi disconnects midway, what was seen is recorded with `complete` false. A reply with no usage records nothing.

**Revocation is by the runner when the Session ends, and by restart.** Tokens live in memory, so a Core restart kills them and `SessionRunner.recover` ends the Sessions anyway. In-flight streams of an ended Session are cancelled.

**pi's end-of-Session stats stay as they are.** `SessionRow.tokens` and `cost_usd` keep pi's numbers for the host path. The gateway's totals are separate columns until the cut-over (Task 14), when the host path goes and one pair can be dropped. Rejected: overwriting one with the other now, which would make a Session's numbers change meaning depending on the flag.

**Failure and edge behaviour**
- No or unknown token: 401 in the provider's error shape; nothing forwarded, nothing recorded.
- Provider unreachable: 502 to pi, nothing recorded. A provider error status passes through unchanged, with its body; no usage means no Fact.
- Credential file missing, unreadable or empty at call time: 503 and a logged error; the key is never in the message.
- Recording fails (the handler raises): logged, the reply is unaffected, and the call's usage is lost. The failure is visible in the log only; accepted until Monitoring exists.
- Request bodies over 32 MiB are refused with 413 (pi sends whole conversations, some with images).
- The gateway binds `127.0.0.1` only. The container Task decides how a container reaches it.
- The Session's own `session_id` comes from the token; a body or header cannot name another.

**Out of scope.** Model tiers per task type, per-Session cost ceilings, rate limiting, a second provider, refreshing OAuth, the Ledger and any cost view, making the gateway mandatory and removing pi's own credential from the host path (Task 14), and the container's network rule (Task 13).

**Open questions, assumed.** (1) The owner provides an Anthropic API key at `gateway_credential_file`; if only the subscription login is available, this Task still builds but cannot be enabled. (2) Port 8766. (3) `httpx` becomes a runtime dependency of Core for the streaming forward; it is the one new dependency. (4) Prices in `pricing.py` are the published per-million rates, filled in by the execute step from Anthropic's pricing page and checked by the owner.

### Plan

Each step is test first, in `tests/gateway/`, and depends only on earlier ones. A fake provider (a small local Starlette app serving canned SSE and JSON, started by the test fixture) stands in for Anthropic, so no test reaches the network.

1. **Read first, change nothing.** `core/broker/{facts,handlers,__init__,server}.py` (the pattern for a Request, handler and `register`), `core/policy/scope.py`, `core/work/sessions/{runner,models,facts}.py`, `core/wiring.py` (the `run_core` loops, `Core`), `core/config.py`, `tests/fakes/fake_pi.py` and `tests/broker/test_runner_integration.py`. Confirm `Router.submit` accepts a `core:*` principal with no app or Task (Core's own principals already do), and that `httpx` is installed in the dev environment; if not, note it in the As built.
2. **Config.** Add `gateway_enabled`, `gateway_port`, `gateway_credential_file`, `gateway_prices` to `Config`. Test in `tests/test_config.py`: defaults, and `extra="forbid"` still holds. Add `httpx` to `platform/pyproject.toml`.
3. **Usage and price.** `core/gateway/usage.py`: a `UsageReader` fed bytes, returning model, the four counts and whether it saw an end; handles SSE split across chunks, a JSON body, and garbage. `core/gateway/pricing.py`: `cost_usd(model, counts, overrides)` returning None for an unknown model. Tests: a canned Anthropic stream read whole and one byte at a time give the same counts; a stream cut before `message_delta` gives the partial counts and `complete` false; a non-streaming body; garbage gives nothing and no exception; cost is computed per kind of token, an override wins, and an unknown model is None.
4. **Request, Fact, handler, scope, projection.** `core/gateway/facts.py`, `handlers.py` (compute cost, append `ModelUsed`), `register(router)`; the `ModelUsed` projector adds to the new `SessionRow` columns, with an Alembic migration in `platform/migrations`. In `core/policy/scope.py`, allow `core:gateway` exactly `ModelUsageRecordRequested`. Tests on an in-memory database: submitting the Request as `core:gateway` appends `ModelUsed` and raises the totals; two calls add; a Session principal and the owner are denied the Request; `assert_complete` passes; a null cost leaves `model_cost_usd` unchanged rather than adding zero.
5. **Token table.** `Gateway.issue`, `revoke`, `lookup`. Tests: tokens are unique and long enough (at least 32 bytes of randomness), a revoked token and a never-issued token look up as None, and issuing twice for one Session gives the second token and keeps the first valid until revoke.
6. **The proxy.** `Gateway.app()`: validate the token, read the credential file, forward with `httpx` as a stream, copy status, content type and body chunks through, feed a `UsageReader`, then submit the Request with `Router.submit` in a thread after the stream ends (also on error, cancellation or disconnect, in a `finally`). Tests with the fake provider and `httpx`'s ASGI transport:
   - a good token streams the provider's bytes unchanged, the provider got the real key and not the token, and `ModelUsed` is recorded for that Session;
   - no token, a wrong token and a revoked token each get 401, and the provider received nothing;
   - a provider 429 or 500 is passed through, with no Fact;
   - a stream the provider cuts leaves `ModelUsed` with `complete` false;
   - a client that disconnects midway leaves a partial record;
   - a missing credential file gives 503, and the key text appears in no response, log record or Fact;
   - a handler that raises does not alter the reply and is logged;
   - a body over the limit gets 413.
7. **Serve it.** `Gateway.run()` runs uvicorn on `127.0.0.1:gateway_port`. In `core/wiring.py`, build the gateway when `gateway_enabled`, check the credential file exists with mode 0600 (refusing to start otherwise), add its `run()` to the loops as the broker's is, and pass it to the runner. Tests in `tests/test_wiring.py`: off by default means no gateway and no loop; on with a missing or group-readable credential file fails at start with a clear message; on with a good file adds the loop.
8. **Runner hook.** When a gateway is present, after `SessionStarted` the runner calls `issue`, writes the per-Session agent directory (`models.json` as in Design; mode 0700 directory, 0600 file), and adds `PI_CODING_AGENT_DIR` and `ROBOT_MODEL_TOKEN` to the env, beside the broker's hook; `revoke` runs in the same `finally` that closes the broker socket. A failed set-up is logged and the Step fails: unlike the broker, a Session without the gateway would run on the owner's login, which is what this Task prevents. Extend `tests/fakes/fake_pi.py` with a mode that, with a script, reads the agent directory's `models.json` and makes one streaming call to its `baseUrl` with the token, against a real gateway on an ephemeral port and the fake provider. Tests in `test_runner_integration.py`: with the flag on, the Session's env has the token and agent directory but no provider key and no owner `auth.json` path, the call leaves `ModelUsed` and totals on the Session row, and after the Session ends the token is refused; with the flag off, the env is exactly as before; a failed agent-directory write fails the Step.
9. **Docs.** In `context/platform-architecture.md` §24, narrow the "model gateway" line: it exists behind a flag for Anthropic, records usage per Session, and is not yet mandatory (Task 14) or locked to the network (Task 13); tiers and ceilings remain §20 deferred. In `README.md` (platform setup), add three lines on the credential file and flag. Apply `document-standards`.
10. **Verify.** Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset. Check each "Must be true" bullet against a test: no credential in the Session (step 8), a Fact per call with totals (steps 4 and 6), token life and 401 (steps 5, 6 and 8), unchanged bytes and recording failure harmless (step 6), default unchanged (steps 7 and 8 with the flag off, and the existing suite including `test_core_is_domain_free` passing unmodified).

### As built

Built as planned, with these departures:

- **The agent directory is `<artifacts>/sessions/<run>/pi-agent`, not `<workdir>/../pi-agent`.** A workdir's parent can be shared by Steps (the echo app's is), so a Session's directory under its own artifacts is the one place that is certainly its own.
- **The Session's env also sets `ANTHROPIC_API_KEY` and `ANTHROPIC_OAUTH_TOKEN` to the token.** Core's own environment passes to pi, so a key in the owner's shell would otherwise reach it; pi prefers `models.json` over those variables, but the Session should hold no provider credential at all.
- **`Gateway` takes `provider_url` and `transport` arguments** (defaults: Anthropic, httpx's own) so tests point it at a fake provider. It also has `lookup`, which the plan named for the token table.
- **A call in flight when its Session's token is revoked stops at its next chunk** rather than being cancelled as a task; when pi exits its connection closes and the call ends anyway.
- **The runner's failed set-up path** records `SessionFailed` and `StepFailed` through `finish`, with the error `gateway set-up failed: ...`.
- **`deploy/install.sh`'s commented config lists the four new settings**, which `tests/test_deploy.py` requires of every `Config` field.
- **§24 had no model gateway line** to narrow; a bullet was added instead.
- **Prices** in `core/gateway/pricing.py` are Anthropic's list prices per million tokens as I know them (Opus 4.5, Opus 4 and 4.1, Sonnet 4 and 4.5, Sonnet 3.7, Haiku 4.5, Haiku 3.5; cache read a tenth of input, cache write five-minute at 1.25x). The environment had no access to the pricing page, so the owner should check them; `gateway_prices` overrides any.
- **`uv.lock`** gains `httpx` as a Core dependency (it was already locked as a dev dependency).
- **Checked:** `platform/check` lint, types and tests pass, except four e2e tests (`tests/e2e/test_paths.py`, `test_project_flow.py`) that fail the same way on `main` before this change.
