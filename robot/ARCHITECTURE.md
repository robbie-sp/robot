# Architecture

> Captures the platform decisions and structural design for this personal AI steward. Updated as decisions are made.
>
> This file covers *how the system is wired* — not what any given domain does. What a mode does lives in that mode's own `SKILL.md` (the `description:` frontmatter is the summary); domain preferences and format rules live in that domain's `CONTEXT.md`.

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

**Connector auth failures — 401 vs 403:** a Google connector call failing isn't automatically "the token expired." A 401 (invalid/expired token) is fixed by a plain reconnect. A 403 ("insufficient scope" / denied on a write while reads on the same connector still succeed) means the OAuth grant itself never included the scope the action needs — a plain reconnect doesn't fix this, since it can silently re-use the same insufficient consent; it needs fully disconnecting and re-granting through Google's consent screen with the needed scope. Neither is fixed by a Claude Code tool-permission toggle (e.g. "always allow write actions") — that only governs whether Claude asks before calling a tool locally, it has no effect on what the underlying Google OAuth token is scoped to. When a domain skill's `[ERROR: ...]` detail (`robot/logging.md`) names an auth failure, it should include the actual status code/class where available rather than defaulting to "token expired, please reconnect" — that phrasing sends Rob toward the wrong fix. (Confirmed case: `scheduler/CONTEXT.md` → Calendar.)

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
│  robot/r-orchestrator/SKILL.md    │
│  • Routes by intent               │
│  • Owns all outbound sends        │
│  • Handles cross-domain requests  │
└──────────────┬────────────────────┘
               │
    ┌──────────────┬──────────────┬──────────────┐
    ↓              ↓              ↓
Scheduler agent    Kid-admin agent    Fitness agent
(subagent)         (subagent)         (subagent)
.claude/agents/    .claude/agents/    .claude/agents/
r-scheduler.md     kid-admin.md       fitness.md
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

Domain skills **never send messenger messages directly**. They return content to the orchestrator, which handles all outbound communication. Domains also never call each other directly — any cross-domain hand-off (e.g. kid-admin flagging a diary date, fitness proposal replies that need scheduler to book them) is brokered by the orchestrator. The specifics of each hand-off are wired in `robot/r-orchestrator/SKILL.md`, not here.

---

## Interface

1. **Messenger channel** (primary mobile channel, via `r-messenger` — see [Platform](#platform) above for the current concrete implementation) — robot sends proactive messages (morning briefs, reminders, confirmations) to Rob via a dedicated bot account. Rob can reply with instructions or questions. Polling via a Routine checks for inbound messages. See `robot/telegram.md` for channel setup. (Previous channel: WhatsApp — see `whatsapp.md`, kept in place unreferenced as a rollback.)
2. **Local Claude Code session** — direct access when at the computer, for anything ad hoc or interactive.

Consequential actions (calendar events, emails sent) are proposed and confirmed via the messenger thread, since Routines run unattended with no in-session approval step. Exceptions: invite accept/decline responses, and kid-admin's diary hand-off (see `kid-admin/CONTEXT.md` → Diary hand-off protocol) — both are acted on immediately and the result is reported to Rob, rather than proposed and waited on.

---

## Domains

Three domains today: **scheduler**, **kid-admin**, **fitness**. Each lives in its own top-level folder (`scheduler/`, `kid-admin/`, `fitness/`) and follows the same shape — see [Domain skill pattern](#domain-skill-pattern) below for what that shape is. Registering a new domain means adding it to the orchestrator's routing table and domain-locations table (`robot/r-orchestrator/SKILL.md`) and to the table below — nothing else in this file changes per domain.

| Domain | Folder | Connector(s) |
|---|---|---|
| Scheduler | `scheduler/` | Google Calendar (primary calendar only) |
| Kid-admin | `kid-admin/` | Gmail (read-only) |
| Fitness | `fitness/` | None — Hevy and Garmin are credential-based unofficial/community API pulls, not Google-connector-backed |

For what each domain does, its state file, and its routine schedule, see that domain's own `CONTEXT.md` and the [Routines](#routines) and [Persistent state](#persistent-state-google-drive) sections below.

---

## Domain skill pattern

Every domain follows the same shape:

1. **`.claude/agents/<domain>.md`** — an agent, not a skill description. Frame it in first person as an assistant ("You are Rob's `<domain>` assistant...") with exactly the tools that domain needs — the relevant MCP connector tools plus `Read`, `Skill`, and `ToolSearch` — nothing else. `ToolSearch` is there because MCP connector tools can start in a deferred, not-yet-callable state in a fresh session; an agent's first action should be resolving its own MCP tools via `ToolSearch` before doing anything else. This is what the orchestrator invokes via the Agent tool (`subagent_type` normally matches the domain name, e.g. `'kid-admin'` — the one exception is scheduler, whose agent is named `r-scheduler` to avoid a name collision with a bundled generic skill also called `scheduler`, see the `orchestrator`/`r-orchestrator` naming note in the [robot/ folder](#robot-folder) table below); it never reads domain files inline.

   **Known issue, unresolved as of 2026-08-04:** `r-scheduler` and `kid-admin`, invoked via the Agent tool inside a cloud Routine's morning-brief run, fail to get their bound Calendar/Gmail/Drive MCP tools — while the orchestrator reaches the same tools directly in that same run, and the identical subagent+tool-binding pattern works fine for a subagent in a local interactive session. So the failure is specific to an Agent-tool subagent spawned inside a headless Routine session.
      - First attempt: `background: false` (pinning the subagent to the foreground, since background subagents get a reduced built-in tool set per Claude Code docs). **Did not fix it** — retested 2026-08-04 23:03 UTC on a Routine run that had the fix live (confirmed via that run's own `git log`), same failure, and if anything a stricter symptom: the subagent had *only* `Read` and `Skill` — `ToolSearch` itself was absent, not just the MCP tool calls failing.
      - Second attempt (current): explicit `mcpServers:` frontmatter entries (`Google_Calendar`/`Gmail` + `Google-Drive`, by connector name) alongside the existing `tools:` allowlist — per Claude Code docs, `mcpServers:` is the actual mechanism for granting a subagent MCP server access, whereas `tools:` is documented as only a filter over an already-inherited pool. Untested as of this writing; both `background: false` and `mcpServers:` are left in place together pending the next Routine morning-brief run.
      - If this still doesn't resolve it, treat it as a platform-level gap in Routines' Agent-tool subagent tool binding rather than something fixable from this repo, and fall back to the orchestrator calling Calendar/Gmail/Drive tools directly for Routine-triggered runs (as it already did, twice, on 2026-08-04) instead of delegating to the domain subagent.
2. **`<domain>/CONTEXT.md`** — format rules and domain preferences, single source of truth per the no-duplication rule.
3. **`<domain>/<mode>/SKILL.md`** — one skill file per mode, with a domain-prefixed skill `name:` (e.g. `kid-admin-weekly-digest`) so mode names don't collide across domains. Each ends its output with the reply text, optionally trailed by `[WARNING: <detail>]` or `[ERROR: <detail>]` per `robot/logging.md`.
4. Register the domain in the orchestrator's routing table and domain-locations table (`robot/r-orchestrator/SKILL.md`) and in this file's Domains table.

A domain can also have internal (non-mode) skills that aren't directly nameable by the orchestrator — e.g. `fitness/hevy-sync/SKILL.md` (invoked only by `fitness-weekly-review` to keep the Hevy API's mechanics out of that skill's own file) or `kid-admin/email-scan/SKILL.md` (invoked by all three of kid-admin's other modes to keep the Gmail search/classify logic in one place). These still get a domain-prefixed `name:` (collision-avoidance still applies) but aren't listed as a "mode" anywhere the orchestrator routes to. Whether an internal skill also emits its own `[WARNING:]`/`[ERROR:]` marker (per `robot/logging.md`) or returns bare structured data for its caller to translate is a per-skill choice, not a fixed rule.

Some internal skills are themselves backed by a script, rather than Claude re-deriving multi-step logic from prose each run — everything else in this repo is Claude following the `.md` specs above. A script lives alongside the skill it backs (e.g. `fitness/hevy-sync/hevy_sync.py` backs `fitness/hevy-sync/SKILL.md`), not in a central location, so the pairing is obvious from the folder. `robot/scripts/` holds the one exception: scripts that back robot-level infrastructure rather than any single domain (see [robot/ folder](#robot-folder) below).

One deliberate exception to point 3: the `memory-consolidate` mode isn't a domain-prefixed skill file — every domain invokes the same shared `robot/memory-consolidate/SKILL.md`, parameterized by domain name, to avoid a near-duplicate copy per domain. See `robot/memory.md`.

Scheduler is the reference implementation: `.claude/agents/r-scheduler.md` + `scheduler/CONTEXT.md` + `scheduler/{morning-brief,invite-check,weekly-digest,handle-request}/SKILL.md`. Kid-admin and fitness both follow the same shape, each with their own internal skill(s) as above.

The driver for this shape is cleaner skills, smaller per-call context, and easier extension — not permission fragmentation. One agent owns its domain's full tool set; splitting further by permission profile is a deliberate non-goal unless a concrete need arises. An agent's tool set is "whatever the domain needs," not a fixed template every agent must match — e.g. fitness's agent has `Bash` (for its data-pull scripts) where scheduler's and kid-admin's don't.

---

## robot/ folder

Files that aren't specific to any one domain — shared mechanics used by every domain, or infrastructure the orchestrator itself owns.

| File | Role |
|---|---|
| `robot/ARCHITECTURE.md` | This file |
| `robot/telegram.md` | Current messenger channel (Telegram) setup and conventions |
| `robot/whatsapp.md` | Previous messenger channel (WhatsApp/Whapi) — inert rollback, not referenced by live routing |
| `robot/logging.md` | Interaction log schema and Drive append mechanics |
| `robot/memory.md` | Domain memory mechanism — `MEMORY.md` capture, monthly `CONTEXT.md` promotion via PR |
| `robot/r-orchestrator/SKILL.md` | Central orchestrator — routes all requests, owns all outbound sends (via `r-messenger`) and all interaction logging |
| `robot/r-messenger/SKILL.md` | Messenger inbound poll + send skill — channel-agnostic by design; see the file's own note for the current channel |
| `robot/memory-consolidate/SKILL.md` | Shared memory-promotion skill, invoked by every domain agent's `memory-consolidate` mode (see [Domain skill pattern](#domain-skill-pattern)) |
| `robot/whatsapp-skill/SKILL.md` | Previous WhatsApp inbound poll skill — inert rollback |
| `robot/scripts/warning_digest.py` | Backs the weekly warning-digest check — see `robot/logging.md` → Flagging |

**Naming note:** this environment ships a bundled, first-party `anthropic-skills` plugin with generic skills of its own — including ones named `orchestrator`, `scheduler`, `morning`, `schedule`, `whatsapp-inbound-poll`, and `consolidate-memory`. A same-named repo skill or agent is ambiguous to the Skill tool's name-based lookup and can silently resolve to the bundled generic version instead of this repo's own, even when the calling prompt references the repo file by path (confirmed: the `orchestrator` skill collided this way in practice — the bundled version was served instead of `robot/orchestrator/SKILL.md`, missing this repo's kid-admin routing, logging, and diary hand-off). The fix is an `r-` prefix on any identifier that actually collides: the orchestrator skill was renamed to `robot/r-orchestrator/SKILL.md` with `name: r-orchestrator`, and `.claude/agents/scheduler.md` was renamed to `.claude/agents/r-scheduler.md` with `subagent_type: 'r-scheduler'`. `r-messenger` (`robot/r-messenger/SKILL.md`, replacing `whatsapp-inbound-poll`) was given the same prefix proactively during its own build, for the same reason. Apply the same prefix to any future skill/agent name if it turns out to collide — most repo names (the domain-prefixed mode skills, `kid-admin`, `fitness`) don't and don't need it.

**Known issue, unresolved as of 2026-08-05:** the `r-` rename above closes the collision for anything that names the skill by its exact renamed identifier (an Agent-tool `subagent_type`, a Skill-tool call by exact `name:`). It does **not** reliably close it for a plain-prose cross-reference. `robot/r-messenger/SKILL.md` Step 4 already named the correct renamed path (`robot/r-orchestrator/SKILL.md`) via a bare "Read and follow `<path>`" instruction, yet a Routine run on 2026-08-05 still got the bundled generic `orchestrator` skill served for that step (caught and discarded before acting on it, per that run's own summary — not silently wrong this time, but the underlying pull is still live). Best-guess root cause, not confirmed: the Skill tool's own system instructions bias a session toward calling it whenever an available skill's name or description matches the task at hand, and the bundled `anthropic-skills:orchestrator` skill's description is a close semantic match for "call the orchestrator" — that pull can apparently win out over a plain "Read" instruction naming the exact file. Current mitigation: cross-references to `r-orchestrator` and `memory-consolidate` (the latter at risk of the same pull against the bundled `consolidate-memory`) now say explicitly *"use the Read tool on the literal path ... don't invoke via the Skill tool"* rather than a bare "Read and follow `<path>`" — see `robot/r-messenger/SKILL.md` Step 4 and the `memory-consolidate` paragraph in each `.claude/agents/*.md`. Whether this closes the gap for good is unverified; the next occurrence (or lack of one) across a few Routine runs is the real test.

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
- **Files:** `messenger-state.json`, `scheduler-state.json`, `kid-admin-state.json`, `fitness-log.json` (see `fitness/CONTEXT.md` § Training log schema), `robot-log-<YYYY-MM>.jsonl` (interaction log, one file per month — see `robot/logging.md`), `scheduler-memory.md` / `kid-admin-memory.md` / `fitness-memory.md` (short-term notes, auto-written by the orchestrator, consolidated into each domain's `CONTEXT.md` monthly via a PR — see `robot/memory.md`)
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

**Direct Drive API trial (Hevy read only, since 2026-08-08):** the MCP connector's `download_file_content` always returns base64, which has to pass through a Claude session's own context to get decoded — proven expensive/fragile for a file the size of `fitness-log.json`. `fitness/hevy-sync/hevy_sync.py` (via `hevy-sync/drive_client.py`) reads `fitness-log.json` directly through the Drive API v3 REST endpoints instead, authenticated as a GCP service account (`GOOGLE_SERVICE_ACCOUNT_JSON`) rather than the MCP connector — a script-only read that never surfaces the raw content in any session's context. This is deliberately narrow: **reads only, for `fitness-log.json`, on the Hevy sync path.** Writes still go through the MCP `create_file` path above, and every other domain's Drive I/O (scheduler, kid-admin, messenger, Garmin's own fields in this same file) is untouched. Confirmed live: the service account can read anything shared with it and can `files.update` (true in-place update, no version accumulation) an *existing* file, but cannot `files.create` — service accounts have no Drive storage quota on a personal/consumer Google account, only Workspace shared drives or domain-wide delegation get around that, and neither applies here. Whether to extend this pattern to Garmin or the other domain state files is an explicit future decision, not assumed by this trial. See `fitness/CONTEXT.md` § Data sources & auth for the credential/setup detail.

Domain-specific context that shouldn't rely on conversational memory (e.g. kids' school structure, current training programme) is stored as files in the relevant domain folder in this repo, not in Drive.
