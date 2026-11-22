# Development app v1 — design

## Intent

Build the smallest working slice of the platform (`context/specification.md`, `context/platform-architecture.md`). It consists of Core, a basic Linux UI centred on the Inbox, and one app, **Development**. Development's Manager breaks a Project into Tasks, runs coding Sessions, and brings Rob each decision as an Inbox Note.

**Why:** bootstrapping. Once v1 works, the rest of the platform, including Development's own improvements and the other apps, is built *through* it. v1 is therefore the **seed** of Core, not a throwaway scaffold. It uses the architecture's real shapes (Notes, Tasks, Projects, Sessions, staged Deliverables, Policy, Facts/History, an app manifest, a Manager role) with as little behaviour in each as will work.

**Finish line:** v1 is done when Rob can raise *"Project: add the attended design conversation"* (Rob agreed to this as the first Project) and the app carries it to merged PRs. That means a breakdown, then per-Task design → PR → merge, then replanning, then cleanup. Every decision reaches Rob as a Note and is answered in place.

## Goals

- A Linux-only UI at `localhost` with three screens (Inbox, Projects, Task detail) and a way to raise a Note.
- A Project decomposes into Tasks. Tasks run **one at a time per Project**, in order. Across Projects, at most **2 Sessions** run at once.
- A Development Manager orchestrates the work and keeps the plan current: an initial breakdown, then a replan after each merge.
- Rob approves at the **autonomy floor**: every plan change, every Task design/plan, and every PR merge is held as a staged Deliverable until he approves it.
- Notes are raised for: a plan change ready for approval; a Task's design/plan ready for approval; a Task's PR ready for approval; a Task that has been updated (merged, abandoned, failed, needs input); and a finished Project.
- GitHub is a **Source**. PR merged, PR closed and comment-added events arrive as material and drive the work.

## Non-goals (v1)

Containers, Tailscale, PWA push, Android, WebAuthn, the general Route/Request log, Ledger beyond per-Session cost, Monitoring, Knowledge store, evals, the ratchet, A2UI, liveness delivery, the dead-man's switch, `doctor`, any app other than Development, parallel Tasks within a Project, attended or open Sessions, and replacing the existing robot. All of these are deferred. Several of them are expected to be the first Projects the app builds for itself.

## Anti-goals

- **Agents acting without Rob, except through approval.** If the seed lets this through by design, the platform's core premise is gone. (In practice the agent *can* bypass it in v1. See Risks.)
- **The Inbox filling with noise.** Notes are only the kinds listed above. Nothing is raised for routine progress such as "session started".
- **A data model that has to be torn up.** Names and shapes follow the specification. Where v1 simplifies, it leaves out fields or behaviour; it does not invent rival concepts.
- **Stale design documents piling up in the repo.** See Design documents.

## Constraints

- Host is rob-mini (Ubuntu, Linux 7). The following are installed: `pi` 1.6, `gh` (logged in as `robbie-sp`), `uv`, `node` 24, Python 3.14, `git` 2.53. The following are **not** installed: podman, docker, tailscale, the `claude` CLI.
- The code goes in this repo (`robbie-sp/robot`), as `platform/` and `apps/development/`, per architecture §17. The existing robot files stay alongside it, untouched.
- Engineering principles from architecture §2 apply: fail loudly, don't over-guard, typed contracts, few documents, single responsibility.
- Rob does not mind if things break. Speed to a working loop matters more than robustness.

## Approaches considered

**Seed vs scaffold.** *Seed* (chosen by Rob): build Core's real shapes now, mostly empty, and grow the tool into the platform. *Scaffold*: port yolo to pi on Linux and retire it later. A scaffold builds something other than itself, which defeats the bootstrapping goal.

**Build order.** *A: all of v1 by hand in one go* (chosen by Rob): it gets broken into subtasks, built by subagents, and submitted as **one large PR**; Rob then uses it and improves it through itself. *B: a two-stage bootstrap*, where only the minimal loop is hand-built and the tool builds the rest. Rob chose A, with a detailed design agreed first.

**Design drafting.** *Unattended drafts reviewed by Note* (chosen by Rob) vs an *attended conversation* like yolo's prep session. The conversation comes after v1, as its first Project.

**PR approval.** *A: approve in the app, and the app merges* (chosen by Rob). *B: Rob merges on GitHub and the app only watches* was the fallback if A proved harder; it isn't harder. A merge Rob does by hand on GitHub is still handled.

**Manager freedom.** *Every plan change approved* (chosen by Rob). This is the starting point for all actions. Autonomy is raised later, with evidence.

## Decisions agreed with Rob

1. Seed of Core. Real concepts and vocabulary from the specification.
2. Unattended Sessions only. Design/plan is drafted unattended and reviewed by Note.
3. Every Development action starts at **always ask**: change plan, approve design, merge PR.
4. Approving a PR's Review Note makes the app merge it. A PR merged on GitHub by hand closes the Task the same way.
5. A comment from Rob on the PR **closes** the open PR Review Note. A Session addresses the comment and pushes. A **new** Review Note is raised once the comments have been addressed.
6. **Design docs:** one working design doc per Project, committed and kept up to date by each Task's PR. The **last Task of every Project is a cleanup Task**. Its PR deletes the Project's design folder after moving anything that must last into code, or into the few long-lived documents (`context/specification.md`, `context/platform-architecture.md`, a repo's `CLAUDE.md`).
7. Manager = fixed code plus an agent. Plain code handles the gates and transitions. Judgement is an agent Session that proposes plan changes.
8. One Task at a time per Project. At most 2 Sessions at once overall.
9. Agents don't escalate. A Session that needs something ends and says what. The Manager raises a Steer Note.
10. A failed Session is retried once, then the Task is Blocked on Rob with a Note.
11. Sessions run as pi in RPC mode **on the host** (no container), in a git worktree per Task, using Rob's existing pi config and skills.
12. UI: a cut-down version of `design/desktop-ui.html` in the same style. A TypeScript web app served by Core at `localhost`, installable from Chrome as an app window. Desktop notifications come from the browser while it's open.
13. GitHub is read by polling `gh` (rob-mini is not internet-exposed). Rob's own comments are Internal and trigger work. Everyone else's are recorded only.
14. Core runs as a systemd user service from its own checkout of `main`. A merge that touches `platform/` raises an Info Note offering a restart. Rob restarts it with a button or by hand. If Core breaks, the fallback is plain pi in a terminal.
15. A Note Rob raises can target an existing Project. It starts a replan with his text as input, and the result comes back as a plan-change Review Note.

---

## How it works

### Shape

```
 Chrome app window (localhost:8765) ── HTTPS-less HTTP + WebSocket ──┐
┌──────────────────────────── Core (Python, systemd --user) ─────────┴─────────┐
│ Client API · Inbox · Task engine · Policy · History(Facts) · Session runner  │
│ Intake(GitHub poller) · App loader · Development Manager (fixed code)        │
└──────┬─────────────────────────────┬───────────────────────────┬────────────┘
       │ pi --mode rpc (stdio)       │ gh / git (subprocess)     │ sqlite
  Session processes in           GitHub (robbie-sp/*)        core.db
  worktrees under data dir
```

There is one process (Core) holding one asyncio event loop. Sessions are child processes.

### Repo layout

```
platform/
  pyproject.toml            # uv project: fastapi, uvicorn, pydantic, pyyaml; dev: pytest, ruff, pyright
  core/
    __main__.py             # start: migrate, load apps, recover, run server + loops
    config.py               # Config (pydantic-settings or TOML) — see Configuration
    db.py                   # connection, migrations runner (user_version), pre-migration copy
    migrations/0001_init.sql
    models.py               # Pydantic contracts: Project, Task, Deliverable, Note, Session, Fact, …
    history.py              # append Fact (same txn as state change); cursor reads
    inbox.py                # raise / answer / clear / close Notes; enforces Invariant 1
    policy.py               # decide(app, action) -> Autonomy
    tasks.py                # Task engine: Project/Task state, deliverables, scheduling Ready tasks
    sessions/runner.py      # starts Sessions within limits, records outcome
    sessions/pi_rpc.py      # the one pi integration module (harness-replaceable)
    intake/github.py        # poller: PR state + comments -> material + Facts
    gh.py                   # thin typed wrapper over `gh`/`git` subprocess calls (fakeable)
    apps.py                 # load apps/*/manifest.yaml; seed Policy on first install
    api.py                  # FastAPI routes + WebSocket
    notifier.py             # pushes Fact notifications to WebSocket clients
  ui/                       # Vite + React + TypeScript; built to ui/dist, served by Core
  tests/
apps/
  development/
    manifest.yaml
    manager.py              # fixed-code Manager role: Fact subscriber
    brief.py                # assembles each Session's prompt from Task state
    prompts/
      role-common.md        # unattended rules, outcome protocol
      plan.md               # breakdown and replan
      design.md
      implement.md
      address.md            # address PR comments / merge failure
      cleanup.md
deploy/
  robot-core.service        # systemd user unit
```

### Stores

Everything lives in **one SQLite file**, `core.db`, under the data dir (default `~/.local/share/robot-core/`). Access is plain SQL with no ORM. Migrations are numbered SQL files, tracked by `user_version`, applied at startup after a copy of the db is made. In v1 there is no per-app `state/<app>.db`, because Development keeps no domain data beyond Projects and Tasks, which are Core's.

Also under the data dir:
- `repos/<owner>/<name>/`: Core's own clone of each target repo. This is never Core's running checkout.
- `worktrees/<task-id>/`: one git worktree per Task.
- `sessions/<session-id>/`: the pi session dir, `events.jsonl` (raw RPC stdout, for the UI log), and `outcome.json`.

**Tables** (columns indicative; the builder finalises them):

| Table | Purpose | Key columns |
|---|---|---|
| `projects` | Goal + evolving Tasks | id, app, slug, title, goal, repo (`owner/name`), base_branch, state (`active`·`done`·`abandoned`), created_at, last_activity_at |
| `tasks` | Unit of work | id, project_id, app, task_type (`plan`·`build`·`cleanup`), seq (order within Project; plan Tasks have none), title, description, state (`ready`·`active`·`blocked`·`done`·`abandoned`), phase (build/cleanup: `design`·`implement`·`address`; plan: null), blocked_on (`owner`·`world`·null), blocked_reason, branch, pr_number, pr_url, failures (consecutive), created_at, updated_at |
| `deliverables` | Staged work awaiting application | id, task_id, kind (`plan_change`·`design`·`pull_request`), status (`staged`·`applied`·`declined`·`superseded`), payload (JSON), created_at, decided_at |
| `notes` | Inbox | id, app, kind (`decide`·`review`·`steer`·`authorise`·`do`·`info`), priority, origin (`manager`·`owner`), title, body_md, project_id, task_id, deliverable_id, responses (JSON list of accepted responses), state (`open`·`answered`·`cleared`·`closed`), answer (JSON), created_at, answered_at |
| `sessions` | One pi run | id, task_id, mode (`unattended`), purpose (phase), state (`running`·`ended`·`failed`·`interrupted`), started_at, ended_at, outcome (JSON), error, tokens, cost_usd, pi_session_file |
| `material` | Items from Sources | id, channel (`github`), external_id (unique), originator, trust (`internal`·`trusted`·`unknown`), project_id, task_id, kind, body, url, created_at, handled_at |
| `policy` | Autonomy per app, per action | app, action, autonomy (`always_ask`·`act_and_report`·`act_silently`) |
| `facts` | History: append-only | id, type, app, project_id, task_id, payload (JSON), at. UPDATE/DELETE are rejected by triggers |
| `cursors` | Fact subscriber positions | subscriber, fact_id |
| `trust` | Originator list | channel, originator, level |

Other notes on the Stores:
- Facts are appended **in the same transaction** as the state change that caused them (architecture §6).
- The Development Manager is a subscriber with a cursor, advanced in the same transaction as whatever it writes, so each Fact is handled exactly once and work resumes after a restart.
- The Notifier reads Facts after each commit and pushes `{fact type, ids}` to WebSocket clients. It holds no cursor; on reconnect the UI simply refetches.

### Configuration

The config lives in one file, `~/.config/robot-core/config.toml`, with these defaults:

```toml
port = 8765
data_dir = "~/.local/share/robot-core"
owner_github_login = "robbie-sp"      # verified originator for Internal trust
repos = ["robbie-sp/robot"]           # selectable when raising a Project
max_sessions = 2
github_poll_seconds = 90
comment_quiet_seconds = 180           # debounce before addressing comments
session_timeout_minutes = 120
merge_method = "squash"
pi_args = []                          # extra args, e.g. ["--model", "…"]
```

### The Development app manifest

`apps/development/manifest.yaml` is the app contract, kept to what v1 reads (validated by a Pydantic model at startup):

```yaml
name: development
subject: Software changes to Rob's GitHub repositories — planning, design, implementation, review, merge.
manager_task_types: [plan]
task_types:
  plan:    {deliverable: plan_change, verification_cost: medium, on_failure: retry_once_then_block}
  build:   {deliverable: pull_request, verification_cost: high, on_failure: retry_once_then_block}
  cleanup: {deliverable: pull_request, verification_cost: medium, on_failure: retry_once_then_block}
actions:                    # Policy defaults, seeded once on first install
  change_plan:   always_ask
  approve_design: always_ask
  merge_pr:      always_ask
channels: [github]
triggers:
  - {on: owner_note,  creates: plan}          # new Project request, or replan if aimed at a Project
  - {on: pr_merged,   creates: plan}          # replan
  - {on: owner_pr_comments, resumes: build}
```

`triggers` is descriptive in v1; `manager.py` implements them directly. The manifest is the place they'll become data later.

### Policy

`policy.decide(app, action) -> Autonomy` reads the `policy` table, which is seeded from the manifest on first install and never re-seeded afterwards. The Manager calls it whenever a Deliverable is staged:

- `always_ask`: the Task becomes **Blocked on owner** and the Manager raises a Review Note. The Deliverable is applied only on approval.
- `act_and_report`: applied at once, plus an Info Note.
- `act_silently`: applied at once, recorded in History only.

All three branches are implemented, because they're trivial and they make the seed real. No ratchet: Rob changes a row by hand (SQL) until there's a UI for it. "Propose then act" is not offered (architecture §9).

### Task model and the flow

There are three task types:
- **plan**: the Manager's judgement work. Its deliverable is a plan change.
- **build**: an ordinary Task. Design, then implement, then PR.
- **cleanup**: the fixed final Task of every Project.

Plan Tasks are Tasks like any other, so they show in History and Task detail. The Project view lists them separately from the ordered build/cleanup list.

**Scheduling rule (Task engine).** A Project may have **at most one Task that is Active or Blocked** at a time. For each Project with none, the next Ready Task is picked: any Ready plan Task first, otherwise the Ready build/cleanup Task with the lowest `seq`. That Task becomes Active and gets a Session, provided fewer than `max_sessions` are running. "Blocked on owner awaiting approval" therefore holds up its Project, and nothing else in that Project runs. That's intended.

**End to end:**

```
Rob raises Note (repo, text)          → Fact OwnerNoteRaised
Manager: create Project(slug,title,goal from text) + plan Task (breakdown) → Ready
  plan Session (read-only worktree of origin/base) → outcome.plan_change
  Manager appends the cleanup Task op to a *breakdown* if absent; stages plan_change
  Policy always_ask → Task Blocked(owner) → Review Note "Plan for <project>"
    Approve           → apply ops (create/edit/drop/reorder Tasks) → plan Task Done
    Request changes   → new plan Session with feedback (same Task, Active)
    Abandon project / Decline (replan only) → Project abandoned / plan Task Done, plan unchanged

build Task (seq n) Ready → Active, phase=design
  Core: fetch; worktree + branch dev/<project-slug>/<seq>-<task-slug> from origin/<base>
  design Session: writes/updates docs/projects/<project-slug>/design.md, section "## Task <seq>: <title>"
                  (Design + Plan subsections), commits, pushes branch
  Manager stages design (payload: commit sha + extracted section markdown) → Review Note
    Approve          → phase=implement, Ready (Task Active continues)
    Request changes  → new design Session with feedback
    Abandon task     → Task Abandoned; branch left; Info none (Rob did it)
  implement Session: implements per approved section, runs tests, updates the section to match
                     what was built, commits, pushes, opens PR (gh pr create --base <base>)
  Manager verifies PR (exists, head = branch), stages pull_request → Review Note (link to diff)
    Approve          → apply: gh pr merge --<merge_method> --delete-branch
                         ok   → on_pr_merged
                         fail → phase=address with the gh error as feedback → address Session
    Request changes  → phase=address with Rob's text → address Session
    Abandon task     → close PR (gh pr close), Task Abandoned
  address Session: fixes feedback / owner comments / merge failure (rebase), pushes to same PR
                   → Manager stages new pull_request → new Review Note

on_pr_merged (from apply, or from the poller if merged on GitHub):
  Task Done; Info Note "Merged: <task>"; if merge touched platform/ → Info Note "Core changed — restart?"
  if Tasks remain → create plan Task (replan) → Ready
     replan outcome "no change" → plan Task Done silently (History only)
  if the merged Task was cleanup → Project done; Info Note "Project complete"

cleanup Task: same as build but skips design (phase starts at implement) with prompt cleanup.md:
  delete docs/projects/<slug>/, moving anything that must last into code or long-lived docs.
```

**Owner comments on a PR** (from Intake):
- An owner comment on a Task's PR records material.
- If the Task has an open PR Review Note, that Note is **closed** (state `closed`, superseded) and its Deliverable is marked `superseded`.
- Once no new owner comment has arrived for `comment_quiet_seconds`, the Task goes to phase=address, Active, and an address Session gets every unhandled owner comment on the PR (issue comments, review comments with file/line, review bodies).
- If more owner comments arrive while the address Session runs, the Manager starts another address round instead of raising the Review Note. The new Review Note comes only once there are no unhandled comments.
- Comments that arrive before the PR's first Review Note (while implementing) are folded in the same way: the Note isn't raised until they're handled.

**PR closed unmerged on GitHub:** the Task is Abandoned, Rob gets an Info Note, and a replan plan Task is created.

**Session needs input** (`outcome.status = needs_input`): the Task becomes Blocked on owner and Rob gets a Steer Note with the question and a free-text answer. His answer makes the Task Ready in the same phase, and the next Session's brief includes the Q&A.

**Session failure:** this covers no outcome file, an invalid outcome, the process exiting early, a timeout, or `status = failed`. The first failure in a row sends the Task back to Ready for one automatic retry. A second failure in a row makes the Task Blocked on owner and raises a Decide Note with the error summary and these responses:
- *Retry*
- *Abandon task*
- *Reply with guidance*: free text, then Ready with the guidance in the brief.

The failure count resets whenever a Session succeeds.

**Restart recovery:** at startup, any Session still marked `running` becomes `interrupted` and its Task returns to Ready in the same phase. This does not count as a failure. Its worktree is reused.

**Owner Note aimed at a Project** (Decision 15): a Note Rob raises with a `project_id` creates a replan plan Task for that Project, with Rob's text as the plan Session's input. This works exactly like a replan after a merge, except the brief leads with Rob's text. Its plan change may also edit the Project's `title`/`goal` (an optional `project` field in the outcome, applied on approval). It respects the scheduling rule: a plan Task goes first among Ready Tasks, but waits behind any Task already Active or Blocked in that Project. To steer a Task that's in flight, Rob uses its Review Note or the PR. An empty plan change raises a short Info Note ("No plan change: <summary>") rather than closing silently, because Rob asked.

**Manual controls in the UI:** abandon Project (open Tasks Abandoned, PRs closed, open Notes closed), and abandon Task.

### Plan change format

A plan Session's outcome carries:

```json
{"status": "done",
 "summary": "why this plan",
 "project": {"title": "…", "goal": "…"},          // breakdown only
 "plan_change": {"ops": [
   {"op": "create", "title": "…", "description": "…", "after": null | <task_id> | "new:<n>"},
   {"op": "edit",   "task_id": 12, "title": "…", "description": "…"},
   {"op": "drop",   "task_id": 13, "reason": "…"},
   {"op": "move",   "task_id": 14, "after": 11}
 ]}}
```

An empty `ops` means no change. Only Tasks that are Ready and have not started (no Session yet) may be edited, dropped or moved; the Manager rejects other ops as an invalid outcome, which counts as a failure. Core renders the ops as a readable markdown list in the Review Note, showing the full resulting Task list with the changes marked.

### Sessions

`sessions/pi_rpc.py` is the only module that knows about pi. It runs:

```
pi --mode rpc --session-dir <data>/sessions/<sid>/pi --name "<project>/<task>/<phase>"
   --append-system-prompt <role-common.md> --append-system-prompt <prompts/<phase>.md>
   --approve <pi_args…>
cwd = worktree;  env: DEV_OUTCOME_PATH=<data>/sessions/<sid>/outcome.json, DEV_TASK_ID, DEV_SESSION_ID
```

How a Session runs:
1. It sends one `prompt` holding the **brief** (built by `apps/development/brief.py`):
   - the Project goal and current Task list
   - this Task's title and description
   - its phase, branch, and design doc path/section
   - any prior feedback and Q&A
   - unhandled comments
   - the merge error, if any
2. It reads stdout as LF-delimited JSON (binary reads, not a generic line reader), appending every record to `events.jsonl`.
3. It answers any `extension_ui_request` by cancelling it (unattended).
4. On `agent_settled`, it calls `get_session_stats` (tokens and cost go on the Session row), closes stdin, and waits for the process to exit, sending SIGTERM if it hasn't exited after 30s.
5. It reads and validates `outcome.json` against the Pydantic `Outcome` model, then records a `SessionEnded` Fact with the outcome or a `SessionFailed` Fact with the error.
6. When `session_timeout_minutes` is reached, it sends `abort`, then shuts the process down, and records a failure.

**The outcome protocol** is set by `role-common.md`. As its last act, the agent writes JSON to `$DEV_OUTCOME_PATH`:

```json
{"status": "done" | "needs_input" | "failed",
 "summary": "one paragraph for Rob",
 "question": "…",                 // needs_input
 "error": "…",                    // failed
 "project": {...}, "plan_change": {...},   // plan
 "pr_number": 123}                // implement / address / cleanup
```

`role-common.md` also says:
- There is no human present. Never ask questions or wait for confirmation. When a decision is needed, end with `needs_input`.
- Never merge or close PRs, and never post GitHub comments. (Pushing to the Task's branch and opening the Task's PR are allowed.)
- Work only inside the worktree.
- Don't use brainstorming-style interactive skills. Planning skills that work alone are fine.

**Context:** pi's normal discovery loads the repo's `CLAUDE.md`/`AGENTS.md`, plus Rob's global pi config and skills. No Knowledge mount in v1.

### Intake: GitHub

`intake/github.py` runs every `github_poll_seconds`. For each Task with a `pr_number` that is not Done or Abandoned:
- `gh pr view <n> --json state,mergedAt,headRefOid,…` → when the PR changes to merged, record a `PrMerged` Fact; when it changes to closed (unmerged), record `PrClosed`.
- It fetches issue comments, review comments and reviews (via `gh api`). Each new item, keyed on its GitHub id, becomes a `material` row:
  - **originator** = the GitHub login, which GitHub has authenticated, so it counts as verified.
  - **trust** comes from the `trust` table: `owner_github_login` is Internal, anything not listed is Unknown.
  - Each new item gets a `MaterialArrived` Fact.
- The Manager reacts only to Internal comments. Others are recorded and shown on Task detail.

**Agent vs owner comments:** agents use the same `gh` login as Rob. They are told never to comment, and as a backstop any comment whose body contains the marker `<!-- dev-agent -->` is ignored. The PR body and commits are not comments, so they aren't affected.

### Inbox and Notes

`inbox.raise(principal, …)` accepts only `owner` or `manager:<app>`, and raises otherwise (Invariant 1 enforced in code). Each Note carries its app, priority, provenance (the Task/Deliverable/material it came from) and its accepted responses.

| Note | Kind | Responses |
|---|---|---|
| Plan for a new Project | review | Approve · Request changes (text) · Abandon project |
| Replan proposal | review | Approve · Request changes (text) · Decline |
| Design/plan ready (Task n) | review | Approve · Request changes (text) · Abandon task |
| PR ready (Task n) | review | Approve & merge · Request changes (text) · Abandon task |
| Session needs input | steer | Answer (text) |
| Task failed twice | decide | Retry · Abandon task · Reply with guidance (text) |
| Merged / Task abandoned (PR closed) / Project complete / Core changed — restart? | info | Acknowledge (restart Note also: Restart now) |
| Owner-raised (new Project, or aimed at a Project) | — (origin owner) | none. The Manager answers by creating the Project or the replan Task; the Note shows as answered with a link |

Answering is an API call. It appends `NoteAnswered`, which the Manager handles. Answered, cleared and closed Notes leave the open list.

### Client API

FastAPI. JSON over HTTP plus one WebSocket. Pydantic models are the contract: `openapi-typescript` generates `ui/src/api.ts` from Core's OpenAPI schema, and a test fails if the committed file is stale.

- `GET /api/notes?state=open` · `GET /api/notes/{id}` · `POST /api/notes` (owner raises: `{text, repo}` for a new Project, or `{text, project_id}`) · `POST /api/notes/{id}/answer` `{response, text?}`
- `GET /api/projects` · `GET /api/projects/{id}` (with Tasks) · `POST /api/projects/{id}/abandon`
- `GET /api/tasks/{id}` (state, Deliverables, Sessions, Notes, material, Facts) · `POST /api/tasks/{id}/abandon`
- `GET /api/sessions/{id}/log`: the `events.jsonl` condensed to assistant text, tool calls and results
- `POST /api/core/restart`: `git pull --ff-only` in Core's checkout, `uv sync`, `npm ci && npm run build` in `platform/ui`, then exit non-zero so systemd restarts Core
- `WS /api/ws`: `{fact, project_id, task_id, note_id}` after each commit

### UI

Vite + React + TypeScript, with `react-markdown` for Note bodies, no component library, and CSS variables taken from `design/desktop-ui.html`: cream `#fbf6f1`, DM Sans, terracotta `#b5573b`, coloured kind pills (Decide blue, Blocked red). Hash routing. On each WebSocket message it refetches what's on screen.

- **Rail:** Inbox (open count) · Projects · Tasks (all open Tasks, filterable by state) · **+ Raise note**.
- **Inbox:** a list grouped into *Needs you* (review/steer/decide) and *For information* (info), newest first. Next to it is a detail pane: the rendered body, provenance links (Project, Task, PR, commit), and response buttons. Text responses use an inline textarea.
- **Projects:** a list of Projects (state, last activity). In the detail pane:
  - the goal
  - the ordered build/cleanup Tasks (state, phase, PR link)
  - the plan Tasks, collapsed
  - an Abandon control
- **Task detail:**
  - state, phase and blocked reason
  - branch and PR link
  - Deliverables (status, rendered payload)
  - Sessions (state, cost, a read-only log viewer)
  - material (GitHub comments, with trust)
  - Notes
  - History (Facts)
  - Abandon
- **Raise note:** a modal with a textarea and a target: *New Project* (with a repo dropdown from config) or an existing active Project (dropdown). Opening it from a Project's page preselects that Project.
- **Notifications:** `Notification` API, with permission asked on first load. A new open Note while the window is hidden triggers a notification with its kind and title; clicking it focuses that Note.

### Deploy and self-hosting

- Core runs from a dedicated checkout, `~/robot-core` (a clone of `robbie-sp/robot` on `main`), as `systemd --user` unit `robot-core.service` with `Restart=always`. This checkout is separate from Core's own working clones under the data dir, where Tasks work.
- When a merge touches `platform/` or `apps/`, Rob gets the "Core changed — restart?" Info Note. *Restart now* calls `/api/core/restart`.
- Migrations run at startup, after copying `core.db` to `core.db.pre-<version>`.
- Rollback is done by hand: check out the previous commit in `~/robot-core`, restore the copy, restart.
- If Core is down, Rob uses pi directly.

### Testing

- **Unit:** pytest for the Task engine transitions, Policy, plan-change application and validation, Note responses, scheduling rule, outcome validation, and the GitHub poller (against a fake `gh`). Pyright strict and ruff run clean.
- **Integration:** `tests/fake_pi.py`, an executable that speaks enough RPC to accept a prompt. It acts out a scenario chosen by an env var: writing files, committing, writing `outcome.json`, needs_input, failing, hanging. Then it emits `agent_settled`. A fake `gh`/GitHub implements PR create/view/merge/close and comments in memory over a local bare git repo.
- **End-to-end test (required):**
  1. Raise a Note.
  2. Approve the breakdown (which includes the cleanup Task).
  3. Approve the design, then the PR, and see the merge.
  4. The replan proposes no change.
  5. A second Task gets an owner comment: the Review Note closes, the address round runs, and a new Review Note appears.
  6. Approve it, then the cleanup Task, and the Project completes.

  Plus the failure, retry and Decide path, the needs_input/Steer path, and restart recovery.
- **UI:** type-check and build as part of `check`. One Playwright smoke test (load Inbox, answer a Note against a seeded db) is optional.
- **No GitHub Actions in v1** (builder's call, confirmed by design author). A single local command, `platform/check` (pytest, pyright, ruff, `api.ts` freshness, UI type-check and build), is the gate. `implement.md` and `address.md` require the agent to run it and pass before pushing or opening a PR. Merges don't wait on GitHub checks. A merge that fails anyway goes to an address Session, as above.
- **Real smoke run (manual, before calling v1 done):** a trivial Project against a scratch GitHub repo (e.g. `robbie-sp/dev-sandbox`) using real pi and gh. Then the finish-line Project.

## Risks accepted

- **Agents run unconfined on the host as Rob**, with his `gh` credentials and filesystem. An agent *could* merge, comment or delete. Only prompts and review stop it. Invariant 4 is honoured by convention, not by enforcement, until containers and a broker exist. That is the first hardening Project after v1.
- **Rob's global pi skills and extensions load in unattended Sessions.** Some (e.g. brainstorming, subagent extensions that prompt for UI) assume a human. Mitigations: the role prompt overrides them, and `extension_ui_request`s are cancelled. If they still misbehave, `pi_args` can pass `--no-skills`/`--skill …` or `--no-extensions`.
- **Self-modification:** a bad merge to `platform/` can break the tool. Recovery is manual (see Deploy).
- **Polling lag:** merges and comments made on GitHub arrive up to ~90s late, plus the 3-minute comment debounce.
- **Same GitHub identity for agent and owner:** agent comments are told apart by the marker convention only.
- **Cost:** every merge triggers a replan Session. That's accepted to keep the plan honest; cost is visible per Session.

## Left to the builder

- Library details: `pydantic-settings` vs plain TOML loading, the FastAPI static-serving setup, and the exact `gh` JSON fields.
- Final column lists and indexes, Fact type names (past tense), and Pydantic model layout.
- The wording of the prompt files, within the rules above.
- How the session log is condensed for display.
- How to break this into subtasks for subagents and order them. The natural seams are: db, models and history · inbox and policy · Task engine and Manager · Session runner and fake pi · GitHub intake and fake gh · API · UI · deploy, plus the end-to-end test.
- Everything here is to be built as **one PR** against `main`.
- **The v1 PR ends with its own cleanup subtask**, per Decision 6 (author's call). Anything that must last moves into code and docstrings, plus a short *current state* note in `context/platform-architecture.md` listing v1's shortcuts against the target (host Sessions, polling, localhost UI, no Route). `CLAUDE.md`'s Layout section gains `platform/`, `apps/` and `deploy/`. This design doc and the implementation plan are deleted in the same PR.
