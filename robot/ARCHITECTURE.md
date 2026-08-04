# Architecture

> Captures the platform decisions and domain structure for this personal AI steward. Updated as decisions are made.

---

## Platform

**Claude Code**, with scheduled/background work running as cloud **Routines** (`claude.ai/code/routines`) against this repo on GitHub.

| Capability | How it is provided |
|---|---|
| Scheduled/background execution | Claude Code Routines — cloud-hosted, cron-triggered; each run is a fresh clone + independent session (no VPS, no dependency on a local machine being awake) |
| Manual/interactive use | Local `claude` CLI session in this repo, at the computer |
| Persistent memory | None at the platform level — all continuity is file-based state stored in Google Drive (see [Persistent state](#persistent-state-google-drive) below), read and written fresh by each run |
| Google Calendar | Google Calendar MCP connector (account-level, connected) |
| Gmail | Gmail MCP connector (account-level, connected) |
| Messenger channel | Abstracted behind the `r-messenger` skill (`robot/r-messenger/SKILL.md`) so nothing else in this repo names the channel directly — see [Skills](#skills). Current implementation: Telegram Bot API (`https://api.telegram.org`) — not an MCP connector; called via Bash/curl with the bot token embedded in the URL (`TELEGRAM_BOT_TOKEN`, set as a Routine environment variable and in a local `.env`). Previous channel: WhatsApp via Whapi.Cloud — see `robot/whatsapp.md`, kept in place unreferenced as a rollback, not yet removed. |
| Google Drive | Google Drive MCP connector — must be connected via the **local app's** MCP settings, not claude.ai connector settings (the latter did not surface Drive tools in Routine/Claude Code sessions) |

Routines push to `claude/`-prefixed branches by default. A prompt can direct a routine to push to `main` instead — Claude Code allows this as long as `main` isn't branch-protected and carries no commits from anyone but Rob, which holds for this repo (private repos on this GitHub plan can't enable branch protection at all). No extra repo configuration is required for state-file commits to land on `main`.

---

## Request flow

All requests — whether inbound from Rob via robot's messenger channel or triggered by a Routine — flow through a central orchestrator before reaching any domain skill.

```
Inbound messenger messages
        ↓
  Messenger polling Routine (hourly)
        ↓
  r-messenger skill
  [thin reader: fetches messages, passes to orchestrator, writes state]
        ↓
┌───────────────────────────────────┐
│          ORCHESTRATOR             │
│  robot/orchestrator/SKILL.md      │
│  • Routes by intent               │
│  • Owns all outbound sends        │
│  • Handles cross-domain requests  │
└──────────────┬────────────────────┘
               │
    ┌──────────────┬──────────────┬──────────────┐
    ↓              ↓              ↓
Scheduler persona  Kid-admin persona  Fitness persona
(subagent)         (subagent)         (subagent)
.claude/agents/    .claude/agents/    .claude/agents/
scheduler.md       kid-admin.md       fitness.md
```

Routine triggers also route through the orchestrator:

```
Routine fires
        ↓
  Orchestrator (triggered with intent: "morning-brief", "weekly-digest", etc.)
        ↓
  Appropriate domain skill
        ↓
  Orchestrator sends reply via r-messenger
```

Domain skills **never send messenger messages directly**. They return content to the orchestrator, which handles all outbound communication.

---

## Interface

1. **Messenger channel** (primary mobile channel, via `r-messenger` — see [Platform](#platform) above for the current concrete implementation) — robot sends proactive messages (morning briefs, reminders, confirmations) to Rob via a dedicated bot account. Rob can reply with instructions or questions. Polling via a Routine checks for inbound messages. See `robot/telegram.md` for channel setup. (Previous channel: WhatsApp — see `whatsapp.md`, kept in place unreferenced as a rollback.)
2. **Local Claude Code session** — direct access when at the computer, for anything ad hoc or interactive.

Consequential actions (calendar events, emails sent) are proposed and confirmed via the messenger thread, since Routines run unattended with no in-session approval step. Exceptions: invite accept/decline responses, and kid-admin's diary hand-off (see [Domains → Kids admin](#kids-admin-kid-admin)) — both are acted on immediately and the result is reported to Rob, rather than proposed and waited on.

---

## Domains

### Scheduler (`scheduler/`)

Calendar awareness, event management, reminders.

- **Connectors:** Google Calendar (primary calendar only)
- **Persona:** `.claude/agents/scheduler.md` — invoked by the orchestrator via the Agent tool, never read inline. See [Domain skill pattern](#domain-skill-pattern) below.
- **Mode skills:** `scheduler/{morning-brief,invite-check,weekly-digest,handle-request}/SKILL.md`, plus the shared `memory-consolidate` mode (`robot/memory-consolidate/SKILL.md`, parameterized by domain — see `robot/memory.md`)
- **Context:** `scheduler/CONTEXT.md`
- **State:** `scheduler-state.json` in Drive (tracks invite IDs already surfaced to Rob) — see [Persistent state](#persistent-state-google-drive)
- **Routines:**
  - Morning brief + invite check — weekdays 7:30am, weekends 8:30am
  - Weekly digest — Sundays 2pm

**Scheduler modes:**

| Mode | Triggered by | What it does |
|---|---|---|
| `morning-brief` | Morning scheduled task | Today + tomorrow events: name, time, location/link. Flags back-to-backs. Then runs invite-check. |
| `invite-check` | Runs after morning-brief | Finds pending invites not yet asked about. Checks for conflicts. Asks Rob to accept/decline via WA. |
| `weekly-digest` | Sunday 2pm task | Following week summary: early starts (<9am), evening events (>7pm), back-to-back days, key all-day events. |
| `handle-request` | Inbound WA scheduling ask | Find free slots, create/reschedule/delete events, answer availability questions. |
| `memory-consolidate` | Monthly memory-consolidation routine | Reads `scheduler-memory.md`, proposes `CONTEXT.md` § Learned additions via the shared skill, prunes the notes file — see `robot/memory.md`. |

Invite responses ("accept"/"decline") are routed via orchestrator → scheduler, acted on immediately, result reported.

### Kids admin (`kid-admin/`)

Monitors school email for Sam (Gordonbrock Primary) and Kate (Prendergast School) for anything Rob needs to act on or know about, cutting out newsletter noise.

- **Connectors:** Gmail (read-only: `search_threads`, `get_message`, `get_thread`)
- **Persona:** `.claude/agents/kid-admin.md` — invoked by the orchestrator via the Agent tool, never read inline. See [Domain skill pattern](#domain-skill-pattern) below.
- **Mode skills:** `kid-admin/{daily-brief,weekly-digest,handle-request,email-scan}/SKILL.md` (`email-scan` is internal — shared by the other three, not orchestrator-routed), plus the shared `memory-consolidate` mode (`robot/memory-consolidate/SKILL.md`, parameterized by domain — see `robot/memory.md`)
- **Context:** `kid-admin/CONTEXT.md`
- **State:** `kid-admin-state.json` in Drive (scan cursor, currently-open flagged items, diary hand-off dedup) — see [Persistent state](#persistent-state-google-drive)
- **Routines:** folded into the existing scheduler routines below, not a new schedule — `daily-brief` runs as part of the weekday/weekend morning-brief routine (self-silencing on non-school days) and `weekly-digest` runs as part of the Sunday weekly digest routine

**Kid-admin modes:**

| Mode | Triggered by | What it does |
|---|---|---|
| `email-scan` | Internal — called by the other three modes | Searches both schools' email domains since the last scan cursor, classifies actionable items (special-day instructions, clubs, homework, PT meetings, diary dates), updates `kid-admin-state.json`. |
| `daily-brief` | Morning scheduled task | Special-day instructions, club deadlines, homework due, PT meetings due today/soon. Silent on weekends. |
| `weekly-digest` | Sunday weekly-digest task | Week-ahead kids section: clubs, homework due, deadlines, diary items — appended after scheduler's own digest. |
| `handle-request` | Inbound WA school/kids question | Answers from current state, re-scanning email only if the question implies new info. |
| `memory-consolidate` | Monthly memory-consolidation routine | Reads `kid-admin-memory.md`, proposes `CONTEXT.md` § Learned additions via the shared skill, prunes the notes file — see `robot/memory.md`. |

Diary-worthy items (inset days, sports days, performances) are flagged via a `[DIARY: ...]` trailer in a mode's output and handed to the scheduler persona by the orchestrator (`robot/orchestrator/SKILL.md` → Step 1b) to actually create the calendar event — kid-admin never touches the calendar directly. See `kid-admin/CONTEXT.md` → Diary hand-off protocol.

Open items: kid-to-club mapping (taekwondo/design/wrap-around care/cheerleading) isn't yet confirmed; Prendergast's email pattern is assumed similar to Gordonbrock's Arbor-based setup but unverified; PDF/attachment parsing and WhatsApp/SMS channels are deferred.

### Fitness (`fitness/`)

Training log, coaching digest, weekly session proposals — training toward Hyrox Manchester Jan 2027.

- **Connectors:** none — both Hevy and Garmin are credential-based unofficial/community API pulls (no MCP connector exists for either), not Google-connector-backed.
- **Persona:** `.claude/agents/fitness.md` — invoked by the orchestrator via the Agent tool, never read inline. See [Domain skill pattern](#domain-skill-pattern) below.
- **Mode skills:** `fitness/{weekly-review,propose-week,handle-request}/SKILL.md`, plus the internal (non-mode) `fitness/{hevy-sync,garmin-sync}/SKILL.md` data-pull skills and the shared `memory-consolidate` mode (`robot/memory-consolidate/SKILL.md`, parameterized by domain — see `robot/memory.md`)
- **Context:** `fitness/CONTEXT.md`
- **State:** `fitness-log.json` in Drive (training sessions, passive metrics, pending week proposal, rotating Hevy + Garmin auth tokens) — see [Persistent state](#persistent-state-google-drive)
- **Routine:** Weekly review + proposal — Sundays 5:30pm (after the 2pm scheduler digest)
- **Status:** Hevy and Garmin data pulls both built and confirmed live.

**Fitness modes:**

| Mode | Triggered by | What it does |
|---|---|---|
| `weekly-review` | Sunday scheduled task | Pulls Hevy strength history via `fitness-hevy-sync` and Garmin run/ride activities + passive metrics via `fitness-garmin-sync`, merges into `fitness-log.json`, analyses against goals/progress markers, produces the coaching digest. Then runs `propose-week`. |
| `propose-week` | Runs after weekly-review, same run | Builds next week's sessions from the fixed template in `fitness/04-weekly-plan.md`, adjusted for adherence/soreness; writes `pending_week_proposal`. |
| `handle-request` | Inbound WA fitness question, manual note, or reply to a pending proposal | Answers ad hoc questions, logs manual/subjective notes (soreness, knee flags), or interprets proposal feedback into an approved session list for the cross-domain hand-off to scheduler. |
| `memory-consolidate` | Monthly memory-consolidation routine | Reads `fitness-memory.md`, proposes `CONTEXT.md` § Learned additions via the shared skill, prunes the notes file — see `robot/memory.md`. |

Proposal replies are routed via orchestrator → fitness (interprets) → scheduler (books), acted on immediately, one confirmation reported — see `robot/orchestrator/SKILL.md` → Fitness proposal replies.

---

## Skills

| Skill | Location | Role |
|---|---|---|
| `r-messenger` | `robot/r-messenger/SKILL.md` | Polls robot's messenger channel for messages from Rob; passes new messages to orchestrator; writes state. Channel-agnostic by design — see the skill file's own note for which channel is currently wired up, or the Platform table above. |
| `orchestrator` | `robot/orchestrator/SKILL.md` | Routes all requests to domain skills; owns all outbound sends (via `r-messenger`); owns all interaction logging; owns error/warning flagging |
| `scheduler` (persona) | `.claude/agents/scheduler.md` + `scheduler/{mode}/SKILL.md` | All calendar and scheduling logic, invoked as a subagent — see [Domain skill pattern](#domain-skill-pattern) |
| `kid-admin` (persona) | `.claude/agents/kid-admin.md` + `kid-admin/{mode}/SKILL.md` | All school/kids-admin email monitoring, invoked as a subagent — see [Domain skill pattern](#domain-skill-pattern) |
| `fitness` (persona) | `.claude/agents/fitness.md` + `fitness/{mode}/SKILL.md` | Training log, coaching digest, weekly session proposals, invoked as a subagent — see [Domain skill pattern](#domain-skill-pattern) |
| `memory-consolidate` (shared) | `robot/memory-consolidate/SKILL.md` | Promotes durable notes from `<domain>-memory.md` into `CONTEXT.md` via a monthly PR; invoked by both domain personas, parameterized by domain name rather than duplicated per domain — see `robot/memory.md` |

A few scripts back specific skills, rather than Claude re-deriving multi-step logic from prose each run — everything else in this repo is Claude following the `.md` specs above:
- `robot/scripts/warning_digest.py` — stdlib-only. Filters the interaction log to warnings in the trailing window. See `robot/logging.md` → Flagging.
- `robot/scripts/hevy_sync.py` — stdlib-only. Refreshes Hevy auth and pulls workout history, backing `fitness/hevy-sync/SKILL.md`. See `fitness/CONTEXT.md` § Hevy.
- `robot/scripts/garmin_sync.py` — depends on the third-party `garminconnect` package (installed fresh each run, see `fitness/garmin-sync/SKILL.md`). Resumes/refreshes a Garmin session and pulls run/ride activities plus passive metrics. See `fitness/CONTEXT.md` § Garmin.

---

## Domain skill pattern

Every domain (scheduler, kid-admin, and fitness today) follows the same shape:

1. **`.claude/agents/<domain>.md`** — a persona, not a skill description. Frame it in first person as an assistant ("You are Rob's `<domain>` assistant...") with exactly the tools that domain needs — the relevant MCP connector tools plus `Read` and `Skill` — nothing else. This is what the orchestrator invokes via the Agent tool (`subagent_type: '<domain>'`); it never reads domain files inline.
2. **`<domain>/CONTEXT.md`** — format rules and domain preferences, single source of truth per the no-duplication rule.
3. **`<domain>/<mode>/SKILL.md`** — one skill file per mode, with a domain-prefixed skill `name:` (e.g. `kid-admin-weekly-digest`) so mode names don't collide across domains. Each ends its output with the reply text, optionally trailed by `[WARNING: <detail>]` or `[ERROR: <detail>]` per `robot/logging.md`.
4. Register the domain in the orchestrator's routing table and domain-locations table (`robot/orchestrator/SKILL.md`) and in this file's Domains/Skills sections.

A domain can also have internal (non-mode) skills that aren't directly nameable by the orchestrator — e.g. `fitness/hevy-sync/SKILL.md` (invoked only by `fitness-weekly-review` to keep the Hevy API's mechanics out of that skill's own file) or `kid-admin/email-scan/SKILL.md` (invoked by all three of kid-admin's other modes to keep the Gmail search/classify logic in one place). These still get a domain-prefixed `name:` (collision-avoidance still applies) but aren't listed as a "mode" anywhere the orchestrator routes to. Whether an internal skill also emits its own `[WARNING:]`/`[ERROR:]` marker (per `robot/logging.md`) or returns bare structured data for its caller to translate is a per-skill choice, not a fixed rule — `kid-admin/email-scan` does the former, `fitness/hevy-sync` and `fitness/garmin-sync` the latter (see each skill's own file).

One deliberate exception to point 3: the `memory-consolidate` mode isn't a domain-prefixed skill file — every domain invokes the same shared `robot/memory-consolidate/SKILL.md`, parameterized by domain name, to avoid a near-duplicate copy per domain. See `robot/memory.md`.

Scheduler is the reference implementation: `.claude/agents/scheduler.md` + `scheduler/CONTEXT.md` + `scheduler/{morning-brief,invite-check,weekly-digest,handle-request}/SKILL.md`. Kid-admin and fitness both follow the same shape, each with their own internal skill as above.

The driver for this shape is cleaner skills, smaller per-call context, and easier extension — not permission fragmentation. One persona owns its domain's full tool set; splitting further by permission profile is a deliberate non-goal unless a concrete need arises. Fitness's persona additionally has `Bash` (for running `robot/scripts/hevy_sync.py` and `robot/scripts/garmin_sync.py`) — the tool set is "whatever the domain needs," not a fixed template every persona must match.

---

## Routines

Each row is a Claude Code cloud Routine (schedule trigger) connected to this GitHub repo, created at [claude.ai/code/routines](https://claude.ai/code/routines). Every run is an independent session — a fresh clone, no memory of prior runs — so any continuity (dedup state, invite tracking) is read from and written to the Drive state files described in [Persistent state](#persistent-state-google-drive). Schedule triggers have a one-hour minimum interval, which is why messenger polling is hourly rather than the 10-minute cadence Cowork used.

Routine cron expressions run in **UTC** with no automatic DST adjustment — the times below are correct for BST (UTC+1, roughly late March–late October); shift by one hour during GMT months, or update the routines when the clocks change.

| Routine | Cron (UTC) | Local time (BST) | What it does |
|---|---|---|---|
| Messenger polling | `4 * * * *` | hourly, :04 past | Runs `r-messenger` → orchestrator |
| Morning brief + invite check (weekdays) | `30 6 * * 1-5` | 7:30am | Orchestrator → scheduler (morning-brief + invite-check) and kid-admin (daily-brief) |
| Morning brief + invite check (weekends) | `30 7 * * 0,6` | 8:30am | Orchestrator → scheduler (morning-brief + invite-check) and kid-admin (daily-brief, self-silences since it's not a school day) |
| Sunday weekly digest | `0 13 * * 0` | 2:00pm | Orchestrator → scheduler (weekly-digest) and kid-admin (weekly-digest), then orchestrator's own warning-digest check (`robot/scripts/warning_digest.py`) — see `robot/logging.md` → Flagging |
| Sunday fitness weekly review | `30 16 * * 0` | 5:30pm | Orchestrator → fitness (weekly-review, auto-runs propose-week after) — deliberately separated from the 2pm calendar digest, evening per Rob's stated training-time preference |
| Monthly memory consolidation | `0 9 1 * *` | 10:00am, 1st of month | Orchestrator → each domain's `memory-consolidate` (shared skill), opens a PR per domain with anything durable found — see `robot/memory.md` |

---

## Persistent state (Google Drive)

There is no platform-level memory system — each Routine run and each local Claude Code session starts fresh. Continuity across runs is entirely file-based, held in a Google Drive folder rather than committed to git (state used to be git-committed; that stopped once Drive was live — see `robot/drive-state-migration.md` history if it still exists).

- **Folder:** `Robot State` — https://drive.google.com/drive/folders/1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv (ID `1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv`)
- **Files:** `messenger-state.json`, `scheduler-state.json`, `kid-admin-state.json`, `fitness-log.json` (sessions, passive metrics, pending week proposal, rotating Hevy auth tokens — see `fitness/CONTEXT.md`), `robot-log-<YYYY-MM>.jsonl` (interaction log, one file per month — see `robot/logging.md`), `scheduler-memory.md` / `kid-admin-memory.md` / `fitness-memory.md` (short-term notes, auto-written by the orchestrator, consolidated into `CONTEXT.md` monthly via a PR — see `robot/memory.md`)
- **Connector:** Google Drive MCP — tools appear as `search_files`, `create_file`, `download_file_content`, `read_file_content`, `get_file_metadata`, `get_file_permissions`, `copy_file`, `list_recent_files`. **No update or delete tool exists on this connector.**

Because there's no way to overwrite or delete a file in place, state I/O uses a create-new + read-latest pattern:

**Reading a state file:**
1. `search_files` with query `parentId = '1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv' and title = '<filename>'`
2. If multiple results come back, take the one with the greatest `modifiedTime`
3. `download_file_content` on that file's `id`, base64-decode to get the raw JSON — do **not** use the `contentSnippet` field from `search_files`, it's markdown-escaped for display and not valid JSON as-is
4. No results = treat as first run (use documented defaults)

**Writing a state file:**
1. `create_file` with `title: '<filename>'`, `parentId: '1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv'`, `textContent: <new JSON>`, `contentMimeType: 'application/json'`, `disableConversionToGoogleType: true`
2. The previous version is **not** deleted — the folder accumulates one file per write, since there's no delete tool available. Periodically clear out stale versions by hand in the [Drive folder](https://drive.google.com/drive/folders/1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv) — this is a known, accepted tradeoff, not a bug.

Domain-specific context that shouldn't rely on conversational memory (e.g. kids' school structure, current training programme) is stored as files in the relevant domain folder in this repo, not in Drive.

---

## What is still to define

- [ ] Kid-admin: kid-to-club mapping, confirmation of Prendergast's email pattern, whether wrap-around care needs a separate provider channel
- [ ] Domain memory: `gh pr create` from a Routine is unverified — confirm `gh` is authenticated against this repo on the first live monthly consolidation run, or fall back per `robot/memory.md` → PR mechanics
