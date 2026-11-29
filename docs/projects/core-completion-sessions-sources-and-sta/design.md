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
