# Development app v1 — design

## Intent

Build the smallest working slice of the platform (`context/specification.md`, `context/platform-architecture.md`):

- **Core**, the platform;
- a basic Linux client centred on the Inbox;
- one app, **Development**, whose Manager carries a Project from the owner's request to merged pull requests. The owner decides at a few gates; everything else is the app's work.

**Why:** bootstrapping. Once v1 works, the rest of the platform is built *through* it: Development's own improvements, the remaining Core components, and the other apps. v1 is therefore the **seed** of Core, not a scaffold. It uses the specification's real concepts with as little behaviour in each as will work:

- Notes, Tasks, Projects, Sessions, Steps;
- Policy over gates;
- one log of Facts that includes Requests;
- an app manifest;
- the Manager role.

**Finish line:** the owner raises *"Project: Attended Sessions for plan Steps"* (the design conversation, deferred from v1) and the app carries it all the way to a completed Project:

1. a Project plan Step;
2. for each Task: plan → execute → validate → merge;
3. a Project plan Step after each merge;
4. the cleanup Task.

Every decision reaches the owner as a Note and is answered in place.

## Goals

- **Client:** Linux only, at `localhost`. Inbox, Projects and Task screens, and raising a Note (for a new Project, or about an existing one).
- **Planning at two levels:** a **Project plan Step** breaks a Project into Tasks and revisits that breakdown as work lands. Each build Task has a **plan Step** before any code is written.
- **Steps:** each Task is worked as separate Steps, *plan → execute → validate*, each done by an unattended Session.
- **A Development Manager** orchestrates the work. It decides what happens next and delegates all of it; it does no agent work itself.
- **Four gates**, declared by the app:
  - `change_project_plan`
  - `accept_task_plan`
  - `merge_pr`
  - `merge_platform_pr` (Invariant 2)

  All start at *always ask*.
- **Notes** for:
  - a Project plan change awaiting approval;
  - a Task plan awaiting approval;
  - a PR awaiting approval;
  - a Task updated: merged, abandoned, blocked by failure, or needing an answer;
  - a Project complete.
- **GitHub is a Source.** PR merged, PR closed and comment items arrive through it and drive the work.

## Non-goals (v1)

The following are deferred. Several are expected to be the app's first Projects.

- **Infrastructure:** containers, Tailscale, Web Push, Android, WebAuthn.
- **Core components:** Ledger beyond per-Session cost, Monitoring, Knowledge, Evals, the Ratchet, A2UI Views, the liveness delivery, the dead-man's switch, `doctor`.
- **Work features:** Attended and Open Sessions, domain requests, Triggers held as data, parallel Tasks within a Project.
- **Apps:** any app other than Development, and the platform app's agent Manager. In v1 the platform app's front door is fixed code that routes every owner-raised Note to Development.
- Replacing the existing robot.

## Anti-goals

- **Agents getting past a gate by design.** In practice an unconfined agent *can* get past one in v1; see Risks.
- **Inbox noise.** Only the Notes listed above. Nothing for routine progress.
- **A model that has to be torn up later.**
  - Names and shapes follow the specification and architecture.
  - Where v1 simplifies, it leaves things out; it does not invent rival concepts.
  - Where v1 adds or refines a concept, the v1 PR writes it back so the documents stay aligned (see Write-backs).
- **Stale design documents piling up.** See Design documents.

## Constraints

- **Host:** rob-mini, Ubuntu (Linux 7).
  - Installed: `pi` 1.6, `gh` (logged in as `robbie-sp`), `uv`, `node` 24, Python 3.14, `git` 2.53.
  - Not installed: podman, docker, tailscale.
- **Repo:** `robbie-sp/robot`, new top-level `platform/`, `apps/` and `deploy/` (architecture §17). The existing robot files stay untouched alongside them.
- **Engineering principles:** architecture §2.
- **Tooling (owner's choice):**
  - SQLAlchemy 2.0 (typed ORM) with Alembic;
  - Pyrefly (Pyre's successor) for type checking;
  - Ruff with `select = ["ALL"]` and a short, documented ignore list;
  - pytest.
- **One subpackage per Core component** (owner's choice).
- Breakage is acceptable. Speed to a working loop matters more than robustness.

---

## Concepts added or refined

All other terms are the specification's and the architecture's, with their meanings unchanged.

1. **Step** (new).
   - **What it is:** a piece of work on a Task or Project, of one **kind** (`plan`, `execute` or `validate`). Each Step is done by one or more Sessions.
   - **Task Steps:** a Task's type declares the Step kinds it moves through, in order:
     - build Tasks: plan → execute → validate;
     - cleanup Tasks: execute → validate.
   - **Repeats:** a kind may recur. Another execute Step follows PR comments or failed validation; another plan Step follows "request changes".
   - **Project Steps:** a Project has plan Steps, one when it is created and another whenever its plan should be revisited.
   - **Step states:** `pending`, `active`, `held` (at a gate), `done`, `failed`.
   - **What stays a Task:** a Task whose Deliverable is proposals is still a Task. Planning *within* a Task or Project is a Step.
2. **Gate** (replaces *action*).
   - **What it is:** a point an app declares where a change needs approval. Policy holds autonomy per app, per gate.
   - **What a gate covers:** a change to the world (merging a PR) or to the app's own plan (changing the Project plan, accepting a Task plan). The changes a Tool can make are simply Tool calls; an app puts a gate in front of the ones that need approval.
   - **Staged Deliverable:** a Step's result held at a gate. The Task's Deliverable is its pull request, and `merge_pr` or `merge_platform_pr` is the gate on applying it.
3. **One log** (refines architecture §6).
   - **The log:** History is a single append-only log of Facts. Every entry records something that happened.
   - **Requests:** a Request is a kind of Fact. It records that a principal asked for something, and it goes to its declared handler (exactly one, for every Request type in v1).
   - **Policy's decision:**
     - **Capability scope:** fixed rules over who may make each Request. This is where Invariant 1 is enforced.
     - **Autonomy:** applies only when the Request names a gate.

     The decision is itself a Fact.
   - **Handlers** append result Facts.
   - **State tables** (Tasks, Notes, …) are **projections**, updated from Facts in the same transaction as the append, and written only by projectors. They are the State store. They are not rebuilt from the log in v1, so History stays a record rather than the home of anything that must be remembered.

## Shape

```mermaid
flowchart LR
  subgraph Browser["Chrome app window (localhost)"]
    UI[client UI]
  end
  subgraph Core["Core — one Python process, systemd --user"]
    client[client] --> route
    route[route] --> policy[policy]
    route --> history[(history: log + projections<br/>core.db)]
    route --> handlers["handlers: inbox · work · tools.github · sources"]
    history --> subs["subscribers: Development Manager · notifier · sources sweep schedule"]
    subs --> route
    handlers --> runner[work.sessions runner]
  end
  UI <-- HTTP + WebSocket --> client
  runner -- "pi --mode rpc (stdio)" --> S["Sessions in Task worktrees"]
  handlers -- gh --> GH[(GitHub)]
```

## Repo layout

`platform` collides with the Python stdlib module name, so the importable package is `core`.

```
pyproject.toml              # uv workspace root: members platform, apps/development
platform/
  pyproject.toml            # package `core`; fastapi, uvicorn, sqlalchemy, alembic, pydantic, pyyaml
  check                     # the one check script: ruff, pyrefly, pytest, api.ts freshness, UI typecheck+build
  alembic.ini
  migrations/
  core/
    __main__.py             # migrate, load registry, recover, start subscribers, serve
    config.py
    db.py                   # SQLAlchemy engine/session, Base, pre-migration copy
    history/                # the log: Fact base model and table, append, cursors and subscriber runner
    route/                  # Request handling: Policy decision, dispatch, projector registry
    policy/                 # capability-scope rules; autonomy per app + gate; seeding from manifests
    registry/               # apps: manifest model, loading apps/*/manifest.yaml, lifecycle
    inbox/                  # Notes: projection and handlers (raise, answer, clear)
    work/
      projects/  tasks/  steps/   # projections and handlers
      sessions/             # runner: limits, timeouts, recovery, context assembly; harness/pi.py is the only pi-aware module
    sources/                # items, originators, trust assignment, sweep schedule
      readers/github/       # fetches PR state and comments, reports originator; never assigns trust
    tools/
      github/               # GitHub Tool: typed wrapper over gh/git (merge, close, fetch, worktrees)
    client/                 # FastAPI routes, WebSocket, static UI, restart
    notifier/               # pushes Facts to connected clients
  ui/                       # Vite + React + TypeScript, built to ui/dist and served by client
  tests/
apps/
  development/
    pyproject.toml          # package `development`
    manifest.yaml
    development/
      manager/              # the Manager role: subscriber, fixed code, delegates everything
      context.py            # the app's part of Session context, called by the runner
      prompts/  common.md  project-plan.md  plan.md  execute.md  validate.md  cleanup.md
deploy/
  robot-core.service
```

Each Core component subpackage owns four things:
- its projection models;
- its Fact and Request types (Pydantic);
- its projectors;
- its handlers.

Components register with `route` and `history` at startup.

## Runtime directory and Stores

Core keeps runtime state outside the repo, in the **runtime directory**. It defaults to `~/.local/share/robot/` and is set by `runtime_dir` in config.

| Path | Holds |
|---|---|
| `core.db` | **History** (`facts`, append-only; triggers reject UPDATE and DELETE) and **State** (projections). Alembic migrates it at startup, after copying it to `core.db.pre-<rev>` |
| `artifacts/sessions/<session-id>/` | Artifacts: pi session files, `events.jsonl` (raw RPC stream), `outcome.json` |
| `repos/<owner>/<name>/` | Core's working clone of each target repo (never Core's own running checkout) |
| `worktrees/<task-id>/` | One git worktree per Task; Project plan Steps use `worktrees/project-<id>/` |

**Projections** (columns indicative; the builder finalises them):

| Table (component) | Holds |
|---|---|
| `projects` (work) | id, app, slug, title, goal, repo, base_branch, state (`active`·`done`·`abandoned`), last_activity_at |
| `tasks` (work) | id, project_id, app, task_type (`build`·`cleanup`), position, title, description, state (`ready`·`active`·`blocked`·`done`·`abandoned`), blocked_on (`owner`·`world`), blocked_reason, consecutive_failures, branch, pr_number, pr_url |
| `steps` (work) | id, task_id *or* project_id, kind, state, input (JSON: feedback, comments, findings, owner text, answers), result (JSON) |
| `sessions` (work) | id, step_id, mode (`unattended`), state (`running`·`ended`·`failed`·`interrupted`), started_at, ended_at, outcome (JSON), error, tokens, cost_usd |
| `requests` (route) | id (= Request Fact id), type, principal, app, gate, state (`allowed`·`held`·`denied`·`approved`·`declined`·`withdrawn`·`done`·`failed`), note_id |
| `notes` (inbox) | id, app, kind (`decide`·`review`·`steer`·`authorise`·`do`·`info`), priority, raised_by, title, body_md, provenance (JSON), responses (JSON), project_id, task_id, request_id, state (`open`·`answered`·`cleared`), answer (JSON) |
| `items` (sources) | id, channel, external_id (unique), originator, verified, trust_level, kind (`pr_comment`·`review_comment`·`review`·`pr_merged`·`pr_closed`), project_id, task_id, body, url, handled |
| `originators` (sources) | channel, originator, trust_level. Unlisted means Unknown; the owner's login is seeded as Internal |
| `autonomy` (policy) | app, gate, level (`always_ask`·`act_and_report`·`act_silently`), pinned |
| `apps` (registry) | name, lifecycle (`live`·`paused`·`retired`), manifest_hash |
| `cursors` (history) | subscriber, fact_id |

## Configuration

`~/.config/robot/config.toml`:

```toml
port = 8765
runtime_dir = "~/.local/share/robot"
owner_github_login = "robbie-sp"   # seeded into originators as Internal
repos = ["robbie-sp/robot"]        # offered when raising a new Project
max_sessions = 2
github_sweep_minutes = 10          # only while some Task has an open PR
session_timeout_minutes = 120
validate_max_rounds = 2
merge_method = "squash"
pi_args = []                       # extra pi args, e.g. ["--model", "…"]
```

## The log and Requests

**Every Fact carries:**
- `id`, `type` (past tense; Requests end in `Requested`), `at`;
- `principal`: `owner`, `manager:development`, or `core:<component>`;
- `app`, `project_id`, `task_id`, `step_id`;
- `request_id`, for Facts that decide or result from a Request;
- a typed `payload`.

```mermaid
sequenceDiagram
  participant P as Principal (owner / Manager / Core component)
  participant R as route
  participant Pol as policy
  participant H as handler
  participant L as history (log + projections)
  participant S as subscribers
  P->>R: submit XRequested
  R->>L: append XRequested
  R->>Pol: decide(principal, app, Request type, gate?)
  alt scope denies
    Pol-->>R: deny
    R->>L: append RequestDenied (and raise to caller)
  else no gate, or gate at act_*
    Pol-->>R: allow
    R->>L: append RequestAllowed
    R->>H: dispatch
    H->>L: append result Facts (projections update in same transaction)
  else gate at always_ask
    Pol-->>R: hold
    R->>L: append RequestHeld (Step → held)
    Note over S: Manager raises the Review Note
  end
  L-->>S: wake (cursor)
```

- **Atomic appends.** A Fact and its projectors commit in one transaction, so a projection never disagrees with the log.
- **Subscribers** are async tasks, each with a cursor in `cursors`, woken after each commit. A subscriber acts only by submitting Requests, and its cursor advances in the same transaction, so each Fact is handled once and work resumes after a restart. A subscriber that raises stops at that Fact.
- **Owner Requests** are never held; the owner is who gates defer to.
- **`act_and_report`:** the Manager also raises an Info Note.

**Request types.** Capability scope is the Principals column; it's fixed code in `policy`.

| Request | Principals | Gate | Handler | Result Facts |
|---|---|---|---|---|
| `NoteRaiseRequested` | owner, manager:* | — (Invariant 1) | inbox | `NoteRaised` |
| `NoteAnswerRequested` | owner | — | inbox | `NoteAnswered`; for a Note on a held Request, also `RequestApproved` / `RequestDeclined` |
| `NoteClearRequested` | manager:* | — | inbox | `NoteCleared` |
| `ProjectCreateRequested` | manager:* | — | work | `ProjectCreated`, `TaskCreated` (the cleanup Task) |
| `StepStartRequested` | manager:* | — | work | `StepStarted`; runner: `SessionStarted` |
| `ProjectPlanChangeRequested` | manager:* | `change_project_plan` | work | `ProjectPlanChanged`, `TaskCreated` / `TaskEdited` / `TaskMoved` / `TaskAbandoned` |
| `TaskPlanAcceptRequested` | manager:* | `accept_task_plan` | work | `TaskPlanAccepted` |
| `PrMergeRequested` | manager:* | `merge_pr`, or `merge_platform_pr` if the PR touches `platform/` | tools.github | `PrMerged` + `TaskCompleted`, or `PrMergeFailed` |
| `RequestWithdrawRequested` | manager:* | — | route | `RequestWithdrawn` |
| `TaskBlockRequested` / `TaskUnblockRequested` | manager:* | — | work | `TaskBlocked` / `TaskUnblocked` |
| `TaskAbandonRequested` | owner, manager:* | — | work (closes any PR via tools.github) | `TaskAbandoned`, `PrClosed` |
| `ProjectAbandonRequested` | owner | — | work | `ProjectAbandoned` |
| `ProjectCompleteRequested` | manager:* | — | work | `ProjectCompleted` |
| `SweepRequested` | owner, core:sources | — | sources | `ItemArrived`… |
| `CoreRestartRequested` | owner | — | client | (process exits; systemd restarts it) |

The Session runner records outcomes as Facts under principal `core:work`: `SessionEnded` with its outcome, `SessionFailed`, `SessionInterrupted`, and the resulting `StepDone` or `StepFailed`.

## Policy

**Autonomy.** `policy.decide` reads the `autonomy` table, which is seeded from each manifest's `policy_defaults` the first time an app is installed and never re-seeded.
- `always_ask`: held. The Step becomes `held`; for a Task's Step, the Task becomes Blocked on owner. The Manager raises a Review Note.
- `act_and_report`: allowed, plus an Info Note.
- `act_silently`: allowed, recorded in History only.

**Invariants:**
- **Invariant 2:** `merge_platform_pr` is `pinned` at `always_ask`, and policy refuses to change a pinned row.
- **Invariant 3:** policy refuses to raise any row above `always_ask` while that gate has no verification set. In v1 no gate has one, so all start and stay at the floor. The other levels exist in code and tests, ready for evidence.

There is no Ratchet in v1, and "propose then act" is not offered.

**Content trust.** `sources` assigns every item its originator's trust level; readers never do. The Manager reacts to all PR comments whatever their trust (owner's decision). This fits Invariant 4: a comment can only cause another execute Step, which pushes to the PR, and merging stays behind its gate.

## The Development app

### Manifest (`apps/development/manifest.yaml`)

Validated by a Pydantic model in `registry`. The keys follow the app contract (specification §6):

```yaml
name: development
subject: >
  Changes to the owner's GitHub repositories: planning, implementation, validation and merge.
  Not deployment; nothing outside a repository.
manager: development.manager:Manager        # the Manager role: fixed code in v1
project_steps: [plan]
task_types:
  build:
    steps: [plan, execute, validate]
    deliverable: a pull request, applied by merge
    verification_cost: high
    on_failure: retry_once_then_block
  cleanup:
    steps: [execute, validate]
    deliverable: a pull request removing the Project's design documents, applied by merge
    verification_cost: medium
    on_failure: retry_once_then_block
gates: [change_project_plan, accept_task_plan, merge_pr, merge_platform_pr]
policy_defaults:
  change_project_plan: always_ask
  accept_task_plan:    always_ask
  merge_pr:            always_ask
  merge_platform_pr:   always_ask      # pinned by policy regardless (Invariant 2)
capabilities:
  consumed:
    tools: [github]
    channels: [github]
```

There are no Triggers in v1. The Manager reacts to Facts directly; Triggers held as data are deferred.

### Manager

The Manager is a subscriber running fixed code under principal `manager:development`. It **decides and delegates, and never does the work.**

**Decides:**
- which Step comes next;
- when to revisit the Project plan;
- when a gate is reached;
- what reaches the Inbox.

**Delegates:**
- every Step to Sessions, through `StepStartRequested`;
- every gated change to the route, through a Request naming the gate.

It reacts to: `NoteRaised` by the owner (routed from the front door), `NoteAnswered`, `StepDone` / `StepFailed`, `RequestHeld` / `RequestApproved` / `RequestDeclined`, `PrMerged` / `PrMergeFailed`, `ItemArrived`, and `TaskAbandoned`.

**Scheduling rule.** Each Project runs at most one Session at a time:
- A started Task works through its Steps to merge or abandonment before the next Task starts. The next is the Ready Task with the lowest position.
- A pending Project plan Step runs as soon as no Session in its Project is running, even while a Task waits at a gate. This is safe because plan changes may only touch Ready Tasks.
- At most `max_sessions` Sessions run overall; Steps wait for a free slot.

### Project flow

```mermaid
flowchart TD
  A[Owner raises Note: new Project] --> B[ProjectCreated + cleanup Task]
  B --> P[Project plan Step]
  A2[Owner raises Note about a Project] --> P
  M[TaskCompleted or TaskAbandoned] -->|Ready Tasks remain| P
  P -->|no change| P0[StepDone; Info Note only if the owner asked]
  P -->|change| G1{{gate: change_project_plan}}
  G1 -->|Approve| AP[Tasks created / edited / moved / abandoned]
  G1 -->|Request changes| P
  G1 -->|Decline| PD[plan unchanged]
  G1 -->|Abandon project| X[ProjectAbandoned]
  AP --> T[next Ready Task starts — see Task flow]
  PD --> T
  T --> M
  M -->|completed Task was cleanup| C[ProjectCompleted → Info Note]
```

- **First plan.** A new Project's first plan is its breakdown; that Note offers *Abandon project* instead of *Decline*.
- **The cleanup Task** is created with the Project and always sits last. A plan change can't edit, move or abandon it.
- **Title and goal.** A Project plan Step may also revise the Project's `title` and `goal`; the change applies on approval.

### Task flow

```mermaid
stateDiagram-v2
  [*] --> Plan: Task starts (worktree + branch)
  Plan --> AcceptTaskPlan: StepDone → TaskPlanAcceptRequested
  state AcceptTaskPlan <<choice>>
  AcceptTaskPlan --> Execute: approved
  AcceptTaskPlan --> Plan: request changes → another plan Step
  Execute --> Validate: StepDone (PR open)
  Validate --> Execute: fail (≤ validate_max_rounds)
  Validate --> Merge: pass, or rounds exhausted (findings listed)
  state Merge <<choice>>
  Merge --> Done: approved → PrMerged
  Merge --> Execute: request changes / comments arrive (Request withdrawn, Note cleared) / merge failed
  Done --> [*]: TaskCompleted → Project plan Step
```

**Plan Step** (build Tasks):
1. On first start, Core creates the worktree and branch `dev/<project-slug>/<position>-<task-slug>` from `origin/<base>`.
2. The Session writes or updates the Task's section in `docs/projects/<project-slug>/design.md`, with *Plan* and *Design* subsections, then commits and pushes.
3. The Manager submits `TaskPlanAcceptRequested`, carrying the commit sha and the section text.

**Execute Step:**
1. The Session implements the accepted plan and updates the design section to match what was actually built.
2. It runs `platform/check`, or the target repo's equivalent named in its `CLAUDE.md`, and must pass.
3. It commits and pushes, and opens the PR with `gh pr create`, or pushes to the existing PR.
4. Its input is whatever sent it back: the owner's feedback, unhandled comment items, validation findings, or a merge error.

**Validate Step:**
1. The Session reviews the PR against the accepted Task plan: plan followed, tests meaningful, design section current, check passing.
2. It never pushes. Its result is `pass` or `fail`, with findings.
3. On `fail`, another execute Step follows, at most `validate_max_rounds` times in a row. After that the merge is requested anyway, with the unresolved findings listed in the Note.

**Before requesting the merge**, the Manager checks for unhandled comment items on the PR. If there are any, another execute Step runs first.

**PR comments:**
1. Each comment becomes an item (`ItemArrived`).
2. If the Task has a held `PrMergeRequested`, the Manager withdraws it (`RequestWithdrawn`) and clears its Note (`NoteCleared`).
3. When no Session is running for the Task, another execute Step runs with every unhandled comment, followed by validate.
4. A **new** Review Note follows once the merge is requested again.
5. Comments after merge are recorded only.

**Merge:**
- **Approval** dispatches to `tools.github`, which runs `gh pr merge --<merge_method> --delete-branch`.
- **`PrMergeFailed`** brings another execute Step, carrying the error.
- **A PR the owner merges on GitHub** arrives as a `pr_merged` item and is handled the same way.
- **A PR closed unmerged on GitHub** abandons the Task, raises an Info Note and starts a Project plan Step.
- **A merge touching `platform/` or `apps/`** also brings a Decide Note: *Core changed — restart now or later?*

**Needs an answer.** When a Session's outcome is `needs_input`, the Task becomes Blocked on owner and the owner gets a Steer Note with the question. The answer unblocks the Task, and another Step of the same kind runs with the question and answer in its input.

**Failure.** This covers no outcome or an invalid one, an early exit, a timeout, or `status: failed`.
- The first consecutive failure: another Step of the same kind.
- The second: Task Blocked on owner, with a Decide Note offering *Retry* · *Abandon task* · *Reply with guidance*.

`consecutive_failures` resets after any successful Step.

**Restart recovery.** At startup, Sessions still `running` become `interrupted`, and the Manager starts another Step of the same kind. This doesn't count as a failure, and the worktree is reused.

### Design documents

**One working design doc per Project**, at `docs/projects/<project-slug>/design.md`. Each build Task has a section in it. The Task's plan Step writes the section, `accept_task_plan` approves it, and execute Steps keep it matching what was built.

**The cleanup Task's PR deletes `docs/projects/<project-slug>/`** after moving anything that must last into code (docstrings, tests) or into the long-lived documents (`context/specification.md`, `context/platform-architecture.md`, the repo's `CLAUDE.md`).

### Session context and outcome

**Context.** The Session runner assembles context (architecture §5), using `development/context.py` for the app's part:
- the Project goal and current Task list;
- this Task's title and description;
- the Step kind;
- branch, PR and design doc section;
- the Step's input.

pi's own discovery adds the repo's `CLAUDE.md`/`AGENTS.md` and the owner's global pi configuration and Skills.

**Outcome.** `prompts/common.md` requires the agent to write JSON to `$DEV_OUTCOME_PATH` as its last act. It's validated against the Pydantic `Outcome` model for the Step's kind:

```json
{"status": "done" | "needs_input" | "failed",
 "summary": "one paragraph for the owner",
 "question": "…",                        // needs_input
 "error": "…",                           // failed
 "plan_change": {"project": {"title": "…", "goal": "…"},
                 "ops": [{"op": "create", "title": "…", "description": "…", "after": null},
                         {"op": "edit", "task_id": 12, "title": "…", "description": "…"},
                         {"op": "move", "task_id": 14, "after": 11},
                         {"op": "abandon", "task_id": 13, "reason": "…"}]},   // Project plan Step
 "pr_number": 123,                       // execute
 "verdict": "pass" | "fail", "findings": ["…"]}   // validate
```

- **Ops** may only touch Ready Tasks, and never the cleanup Task. Anything else makes the outcome invalid, which counts as a failure.
- **The plan Note** renders the resulting Task list with the changes marked.

**Common rules for every Session:**
- No one is present: never ask or wait; end with `needs_input` instead.
- Never merge or close PRs, and never comment on GitHub.
- Work only inside the worktree.
- Avoid interactive Skills.

### Sessions (`work/sessions`)

`harness/pi.py` is the only module that knows pi. It starts:

```
pi --mode rpc --session-dir <runtime>/artifacts/sessions/<sid>/pi \
   --name "<project>/<task>/<step-kind>-<step-id>" --approve \
   --append-system-prompt prompts/common.md --append-system-prompt prompts/<kind>.md <pi_args…>
cwd = worktree; env DEV_OUTCOME_PATH, DEV_TASK_ID, DEV_STEP_ID, DEV_SESSION_ID
```

How the runner handles a Session:
1. Sends one `prompt` with the context.
2. Reads stdout as LF-framed JSON (binary reads), appending every record to `events.jsonl`.
3. Cancels any `extension_ui_request`.
4. On `agent_settled`: calls `get_session_stats` to get tokens and cost, closes stdin, waits up to 30s, then sends SIGTERM.
5. Validates `outcome.json` and appends the resulting Facts.
6. On timeout: sends `abort`, shuts the process down, and records a failure.

### Sources: GitHub (`sources`)

- **Channel.** GitHub is a channel (specification §9). The reader `sources/readers/github` fetches:
  - PR state, via `gh pr view <n> --json state,mergedAt,mergedBy,…`;
  - issue comments, review comments and reviews, via `gh api`.

  For each, it reports the originator (the GitHub login, which GitHub authenticates, so `verified`).
- **Items.** `sources` stores each new one as an item keyed on its GitHub id, assigns the trust level from `originators`, and appends `ItemArrived`.
- **Sweep schedule.** `sources` submits `SweepRequested` every `github_sweep_minutes`, **only while at least one Task has an open PR**. With no open PRs, nothing is polled.
  - The owner can sweep at once from the client (*Check GitHub now*).
  - Merges Core performs itself need no sweep.
- **Self-echo.** Agents are told never to comment. As a backstop against loops, a comment containing `<!-- robot-agent -->` is stored with `handled = true` and causes no work. This filters the system's own output, not originators.

### Notes

The Manager raises every Note except those the owner raises. Each Note stands alone (architecture §12) and carries its app, priority and provenance: Project, Task, Step, Request, commit, PR and items.

| Note | Kind | Accepted responses |
|---|---|---|
| Project plan: a new Project's breakdown | review | Approve · Request changes (text) · Abandon project |
| Project plan: a change | review | Approve · Request changes (text) · Decline |
| Task plan awaiting approval | review | Approve · Request changes (text) · Abandon task |
| PR awaiting approval (validation findings, diff link) | review | Approve & merge · Request changes (text) · Abandon task |
| Session needs an answer | steer | Answer (text) |
| Step failed twice | decide | Retry · Abandon task · Reply with guidance (text) |
| Core changed — restart? | decide | Restart now · Later |
| Merged · Task abandoned · Project complete · No plan change (owner asked) | info | Acknowledge |
| Raised by the owner (new Project, or about a Project) | — | none; shown answered, linking to what it started |

### Client

**HTTP** (FastAPI). Every command becomes a Request from principal `owner`:
- `POST /api/notes` with `{text, repo}` or `{text, project_id}`
- `POST /api/notes/{id}/answer` with `{response, text?}`
- `POST /api/tasks/{id}/abandon`, `POST /api/projects/{id}/abandon`
- `POST /api/sources/github/sweep`, `POST /api/core/restart`

**Reads** come straight from the Stores: Notes, Projects, Tasks (with Steps, Sessions, Requests, items, Notes and Facts), and Session logs (condensed from `events.jsonl`).

**WebSocket:** the notifier sends `{fact_type, ids}` after each commit, and the UI refetches what's shown. TypeScript types are generated from the OpenAPI schema (`openapi-typescript`); `check` fails if the committed file is stale.

**Restart:** `git pull --ff-only` in Core's checkout, `uv sync`, UI build, then exit non-zero so systemd restarts Core.

**UI:** Vite + React + TypeScript, with `react-markdown` and no component library. Styling uses CSS variables from `design/desktop-ui.html` (cream `#fbf6f1`, DM Sans, terracotta `#b5573b`, coloured kind pills). Hash routing.
- **Rail:** Inbox (open count) · Projects · Tasks · **+ Raise note** · *Check GitHub now*.
- **Inbox:** list grouped into *Needs you* and *For information*. The detail pane shows the rendered body, provenance links and responses, with an inline textarea for text answers.
- **Projects:**
  - list (state, last activity);
  - detail: goal, ordered Tasks (state, current Step, PR), Project plan Steps (collapsed), *Raise a note about this Project*, Abandon.
- **Task:** state, blocked reason, branch and PR; then:
  - Steps in order, each with its Sessions (state, cost, log) and result;
  - Requests and decisions;
  - items (with trust level);
  - Notes;
  - History;
  - Abandon.
- **Raise note:** text plus target, either *New Project* (repo) or an active Project.
- **Notifications:** browser Notification API. A new open Note while the window is hidden raises a notification, and clicking it focuses the Note.

### Deploy

- **Running checkout:** Core runs from `~/robot-core`, a dedicated checkout on `main`, as a `systemd --user` unit with `Restart=always`.
- **Migrations:** Alembic runs at startup, after the database copy.
- **Rollback, by hand:** previous commit plus the copied database.
- **If Core is down:** the owner uses pi directly.

### Testing

- **Unit:**
  - route and policy (capability scope, autonomy levels, pinned and floor rules, held / approved / declined / withdrawn);
  - projectors and the `facts` immutability triggers;
  - cursors;
  - each Manager reaction;
  - the scheduling rule;
  - plan-change and outcome validation;
  - the GitHub reader and trust assignment against a fake GitHub Tool;
  - Note responses.
- **Fakes:**
  - `tests/fake_pi.py` speaks enough RPC to take a prompt. It acts out a scenario chosen by env var (edit, commit, push, open PR, write outcome, needs_input, fail, hang), then emits `agent_settled`.
  - A fake GitHub Tool keeps PRs, comments, merges and closes in memory over a local bare repo.
- **End to end (required):**
  1. Raise a Note, then approve the breakdown.
  2. Task 1: plan → approve → execute → validate fail → execute → validate pass → approve merge.
  3. A Project plan Step with no change.
  4. Task 2: a comment while it waits at `merge_pr` → Note cleared, execute, validate → new Review Note → merge.
  5. A Note about the Project → plan change → approve.
  6. Cleanup → Project complete.

  Plus: failure → retry → Decide, needs_input → Steer, merge failure, restart recovery, a PR closed on GitHub, and a PR touching `platform/` using `merge_platform_pr`.
- **UI:** typecheck and build in `check`. Optionally, one Playwright smoke test.
- **Real smoke run (manual, before v1 is called done):** a small, genuinely useful Project against `robbie-sp/robot` itself, outside `platform/` and `apps/` (its PRs target `main`, which doesn't yet have v1), with real pi and gh. Then the finish-line Project.

---

## Write-backs (part of the v1 PR)

The specification and architecture must agree with v1.

**`context/specification.md`:**
- §8: add **Step**, and "a Session works on a Step of a Task or Project".
- §8 Trigger: "creates Tasks or starts Steps".
- Replace *action* with **gate** in:
  - §5 Policy;
  - §6: the contract row *Policy defaults*, Lifecycle, Evals;
  - §9;
  - §11: Invariants 3 and 4;
  - §13: open questions.
- §6 contract: add **Gates**, and Steps under Task types.
- §13: the *Approval as a Task state* question is answered: Step `held`, Task Blocked on owner.

**`context/platform-architecture.md`:**
- One log, with Requests as Facts and State as projections: §1, §3, §4 (Request, Fact, Handler), §5, §6, §14.
- *action* → **gate**: §3, §4 (Action, Staged Deliverable), §5 (Policy, Ratchet), §6, §9, §11, §19, §20, §21.
- Capability scope as the fixed part of Policy's decision: §5, §7, §19.
- Intake → **Sources**, with readers under it, and `MaterialArrived` → `ItemArrived`: §3, §5, §8, §19, §20.
- "Clear" is used consistently for Notes (already the architecture's word).
- §9 "two Tasks" rule: qualified. Changes to the world inside one Task's Steps (push, then react to comments) are allowed.
- §10, §16: "capture step" → "capture".
- A short **current state** section listing v1's shortcuts:
  - host Sessions;
  - polling;
  - localhost client;
  - a fixed-code front door;
  - no Ratchet, Knowledge, Evals or Monitoring.

**`CLAUDE.md`:** Layout gains `platform/`, `apps/` and `deploy/`.

**Cleanup:** the PR's last work package deletes this design doc and the implementation plan (Decision 6).

## Decisions agreed with the owner

1. **Seed of Core**, using the specification's concepts and vocabulary.
2. **Unattended Sessions only.** The design conversation is the first Project.
3. **Every gate starts at always ask**; autonomy is raised later, with evidence.
4. **Approving `merge_pr` makes the app merge.** A merge on GitHub is handled the same way.
5. **A PR comment clears the open PR Review Note.** A new one follows once the comments are addressed.
6. **One design doc per Project**, kept current by each PR. The cleanup Task deletes it after moving what lasts into code or long-lived docs.
7. **The Manager decides and delegates; it does no work.**
8. **One Session per Project at a time**, at most 2 overall.
9. **Agents don't escalate.** `needs_input` becomes a Steer Note from the Manager.
10. **Failures:** another Step once, then a Decide Note.
11. **Sessions:** pi in RPC mode on the host, a worktree per Task, the owner's pi configuration.
12. **Client:** a cut-down version of the reference design at localhost, with browser notifications.
13. **GitHub is a Source**, swept every 10 minutes only while a PR is open. All comments cause work.
14. **Core runs as a systemd user service**, with a restart Note and button.
15. **A Note the owner raises can be about a Project**, and starts a Project plan Step.
16. **Tooling:** SQLAlchemy, Pyrefly, Ruff with every rule set, one subpackage per Core component.
17. **Steps:** plan, execute, validate on Tasks; plan on Projects. Planning within a Task or Project is never a Task.
18. **Validate is in v1.**
19. **Gates** (renamed from *action*) are points an app declares for approval. Policy holds autonomy per gate.
20. **One log of Facts**, of which Requests are a kind. State tables are projections.

## Approaches considered

- **Seed vs scaffold:** seed chosen.
- **Build order:**
  - *All of v1 in one go* (chosen): work packages, built by subagents, submitted as one PR.
  - *A two-stage bootstrap*: not chosen.
- **Design drafting:** unattended, reviewed by Note (chosen), vs an attended conversation (later).
- **PR approval:** the app merges on approval (chosen), vs merging on GitHub.
- **Manager freedom:** every gate approved (chosen), vs approving only the breakdown, vs telling after.
- **Planning:** Steps (chosen), vs a planning Task, vs child Tasks. Both alternatives make planning a Task.
- **Policy scope:** autonomy per declared gate (chosen), vs per Request type (too broad).
- **Log:** one log with Requests as Facts and projections (chosen), vs separate Requests and Facts, vs full event sourcing.

## Risks accepted

- **Agents run unconfined on the host as the owner**, with his `gh` credentials. Gates bind the Manager's Requests, not an agent's shell. Containers and a broker are the first hardening Project.
- **The owner's global pi Skills and extensions load in unattended Sessions.** Mitigations: the common prompt and cancelling UI requests. `pi_args` can restrict further.
- **Self-modification:** a bad merge can break Core. Recovery is manual.
- **Up to 10 minutes' lag** on comments and on merges made on GitHub.
- **Agent and owner share a GitHub identity.** Only the self-echo marker separates their comments.
- **Cost:** a Project plan Step after every merge, and up to 2 validate rounds per execute.

## Left to the builder

- Library details, `gh` JSON fields, final columns and indexes, and Fact payload models.
- Prompt wording, within the rules above.
- Condensing Session logs for display.
- How to break the build into **work packages** for subagents. Natural seams:
  1. history, route and policy;
  2. registry and the manifest;
  3. inbox;
  4. work;
  5. the Session runner and fake pi;
  6. the GitHub Tool, Source and fake;
  7. the Manager;
  8. client and notifier;
  9. UI;
  10. deploy;
  11. the end-to-end test;
  12. write-backs;
  13. cleanup.
- Everything is built as **one PR** against `main`.
