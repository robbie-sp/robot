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
| Messenger channel | Abstracted behind the `r-messenger` skill (`.claude/skills/r-messenger/SKILL.md`) so nothing else in this repo names the channel directly — see [Skills](#skills). Current implementation: Telegram Bot API (`https://api.telegram.org`) — not an MCP connector; called via Bash/curl with the bot token embedded in the URL (`TELEGRAM_BOT_TOKEN`, set as a Routine environment variable and in a local `.env`). Previous channel: WhatsApp via Whapi.Cloud — see `robot/whatsapp.md`, kept in place unreferenced as a rollback, not yet removed. |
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
┌──────────────────────────────────────────────┐
│                 ORCHESTRATOR                 │
│    .claude/skills/r-orchestrator/SKILL.md    │
│ • Routes by intent                           │
│ • Owns all outbound sends                    │
│ • Handles cross-domain requests              │
└──────────────────┬───────────────────────────┘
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

Domain skills **never send messenger messages directly**. They return content to the orchestrator, which handles all outbound communication. Domains also never call each other directly — any cross-domain hand-off (e.g. kid-admin flagging a diary date, fitness proposal replies that need scheduler to book them) is brokered by the orchestrator. The specifics of each hand-off are wired in `.claude/skills/r-orchestrator/SKILL.md`, not here.

---

## Interface

1. **Messenger channel** (primary mobile channel, via `r-messenger` — see [Platform](#platform) above for the current concrete implementation) — robot sends proactive messages (morning briefs, reminders, confirmations) to Rob via a dedicated bot account. Rob can reply with instructions or questions. Polling via a Routine checks for inbound messages. See `robot/telegram.md` for channel setup. (Previous channel: WhatsApp — see `whatsapp.md`, kept in place unreferenced as a rollback.)
2. **Local Claude Code session** — direct access when at the computer, for anything ad hoc or interactive.

Consequential actions (calendar events, emails sent) are proposed and confirmed via the messenger thread, since Routines run unattended with no in-session approval step. Exceptions: invite accept/decline responses, and kid-admin's diary hand-off (see `kid-admin/CONTEXT.md` → Diary hand-off protocol) — both are acted on immediately and the result is reported to Rob, rather than proposed and waited on.

---

## Domains

Three domains today: **scheduler**, **kid-admin**, **fitness**. Each lives in its own top-level folder (`scheduler/`, `kid-admin/`, `fitness/`) and follows the same shape — see [Domain skill pattern](#domain-skill-pattern) below for what that shape is. Registering a new domain means adding it to the orchestrator's routing table and domain-locations table (`.claude/skills/r-orchestrator/SKILL.md`) and to the table below — nothing else in this file changes per domain.

| Domain | Folder | Connector(s) |
|---|---|---|
| Scheduler | `scheduler/` | Google Calendar (primary calendar only) |
| Kid-admin | `kid-admin/` | Gmail (read-only) |
| Fitness | `fitness/` | None — Hevy and Garmin are credential-based unofficial/community API pulls, not Google-connector-backed |

For what each domain does, its state file, and its routine schedule, see that domain's own `CONTEXT.md` and the [Routines](#routines) and [Persistent state](#persistent-state-google-drive) sections below.

---

## Domain skill pattern

Every domain follows the same shape:

1. **`.claude/agents/<domain>.md`** — an agent, not a skill description. Frame it in first person as an assistant ("You are Rob's `<domain>` assistant..."). **No `tools:` or `mcpServers:` frontmatter** — every domain agent inherits the session's full tool pool, which is the documented default when `tools:` is omitted. An agent's first action should still be resolving its MCP tools via `ToolSearch`, since connector tools can start in a deferred, not-yet-callable state in a fresh session, and it should search by keyword rather than by exact name: **the same connector has different server names in different environments** — `mcp__Google_Calendar__*` / `mcp__Gmail__*` / `mcp__Google-Drive__*` in a cloud Routine (from the routine's `mcp_connections[].name`), but `mcp__<connector-uuid>__*` in a local session. No single hardcoded allowlist can be correct in both, which is why there isn't one. If narrowing is ever wanted again, use `disallowedTools` (which subtracts from the inherited pool) rather than `tools:` (which replaces it), and see the known issue below first. This is what the orchestrator invokes via the Agent tool (`subagent_type` normally matches the domain name, e.g. `'kid-admin'` — the one exception is scheduler, whose agent is named `r-scheduler` to avoid a name collision with a bundled generic skill also called `scheduler`, see the `orchestrator`/`r-orchestrator` naming note in the [robot/ folder](#robot-folder) table below); it never reads domain files inline.

   **Known issue, still unresolved as of 2026-08-09 — confirmed platform-level, not fixable from this repo:** `r-scheduler` and `kid-admin`, invoked via the Agent tool inside a cloud Routine, consistently fail to get their bound Calendar/Gmail/Drive MCP tools, while the orchestrator reaches the same tools directly in that same run and the identical subagent config works fine in a local interactive session.
      - First attempt: `background: false` (pinning the subagent to the foreground). **Did not fix it** — retested 2026-08-04 23:03 UTC, same failure, and if anything stricter: the subagent had only `Read` and `Skill`, `ToolSearch` itself absent.
      - Second attempt: explicit `mcpServers:` frontmatter (`Google_Calendar`/`Gmail`/`Google-Drive`) alongside the `tools:` allowlist. **Did not fix it** — retested across 8+ Routine runs from 2026-08-05 through 2026-08-09, identical failure every time.
      - Third attempt (2026-08-09): retried `mcpServers:` with the connectors' exact UI display names (`Google Calendar`/`Google Drive`, with a space — confirmed from claude.ai → Settings → Connectors, since the original values had never been verified against the actual UI). **Also did not fix it** — a live morning-brief Routine test with the corrected names failed identically, and this run was worse than the recurring pattern: no fallback brief went out at all, just an error alert.
      - **Isolated with a one-time diagnostic** (`.claude/agents/test-mcp-binding.md`, a throwaway subagent with `tools: Read, ToolSearch` and both `mcpServers:` name candidates, spawned via a dedicated Routine trigger and reporting to a result file instead of Telegram — see `git log` around 2026-08-09 for the commits, since throwaway): the subagent had **only `Read`** — not even `ToolSearch`, a plain built-in tool with no MCP or connector-naming involved at all. This proves the failure is one layer earlier than connector-name resolution: **Agent-tool subagents spawned inside a headless Routine session do not reliably receive their declared `tools:` list**, full stop. Connector display names were never the blocker; two of the three fix attempts above were chasing the wrong layer.
      - **Fourth attempt (2026-08-09, in flight):** a cross-session review found two things the previous four days never checked, both of which make the "platform-level, not fixable from this repo" conclusion premature.
        1. **The routines' own `allowed_tools` never included `Agent`, `Skill`, `ToolSearch`, or any `mcp__*` entry.** All five production routines carried `session_context.allowed_tools = ["Bash","Read","Write","Edit","Glob","Grep"]` (read live via `RemoteTrigger action:list`). The 08-09 diagnostic's result fits this exactly: that trigger allowed `["Bash","Read","Write","Agent"]`, the test agent declared `tools: Read, ToolSearch`, and the subagent received exactly the intersection — `Read`. The 08-04 symptom ("only `Read` and `Skill`") fits the same shape. This is a hypothesis with an exact numerical fit, not a proof, but it is a Routine-config variable, not a platform limit.
        2. **The connector names reverted on 2026-08-09 were the correct ones.** Live `mcp_connections[].name` values are `Google_Calendar`, `Gmail`, `Google-Drive`, `Blueticks`, `Claude_Code_Remote` — all five live routines agree. The `/schedule` skill states this field must match `[a-zA-Z0-9_-]`, so the UI display names with spaces (`Google Calendar`, `Google Drive`) were structurally invalid, not merely ineffective. Attempt 2's values were right; the frontmatter is now back on them.
        - Changes made: connector names reverted; `run_in_background: false` mandated at every Agent call site in `robot/r-orchestrator/SKILL.md` (a background subagent loses most built-ins, and `background: false` in agent frontmatter does *not* force foreground — only `true` is defined, so foreground is forcible only from the call site); `Agent`, `Skill`, `ToolSearch` and the three `mcp__<connector>` entries added to every routine's `allowed_tools`.
        - **Result — did not fix it.** Live test run 2026-08-09 20:17 UTC (`robot-morning-brief-weekdays`, with all of the above in place): `r-scheduler` again received no Calendar MCP tools and the orchestrator fell back to direct calls. Partial improvement only — both subagents did spawn and execute their skill logic, and the brief was delivered rather than erroring out as the 18:15 run had. So the `allowed_tools` gap was real but is not sufficient on its own.
      - **Fifth attempt (2026-08-09, in flight):** the `tools:` allowlists could never have resolved inside a Routine in the first place, because **the same connector has a different server name in each environment**. The lists named `mcp__901a6982-…__list_events` (the connector-UUID form this account's *local* sessions expose); a Routine attaches the same connector under `mcp_connections[].name`, so there it is `mcp__Google_Calendar__list_events`. Every MCP entry in every agent's `tools:` was therefore unresolvable in a Routine and silently dropped, leaving only the built-ins that happened to match — which is exactly the observed behaviour, and also explains why the identical config always worked locally. Fix: dropped `tools:` and `mcpServers:` from all three agents entirely so they inherit the full pool (the documented default), and rewrote each agent's opening instruction to resolve its tools by `ToolSearch` *keyword* rather than by exact name.
      - **Current position:** the direct-tool-call fallback in the orchestrator stays in place and remains the thing that has reliably delivered every brief/digest since 2026-08-04 — do not remove it until a Routine run demonstrably binds subagent tools. If the fourth attempt fails too, the next step is **not** more frontmatter permutations: take Gmail and Calendar off MCP entirely and onto direct Google API v3 calls with a user OAuth refresh token, the same pattern already proven here for Drive (`robot/scripts/drive_client.py`), Hevy, and Garmin. Note a service account cannot substitute for Gmail/Calendar on a personal Google account — those APIs need domain-wide delegation, so a user-consent refresh token is required.
      - **Fallback procedure, and a gap it had:** the fallback itself — when it triggers, and that it must also perform any state write-back the bypassed skill owned, not just the bypassed skill's primary action — is now written down in `.claude/skills/r-orchestrator/SKILL.md` → "Direct-call fallback". It wasn't, until a stale `pending_invite_decisions` entry (`scheduler-state.json`, "Jen & Kids HH") was found two weeks after a direct-call accept on 2026-08-05: the fallback had reproduced the Calendar action but not `scheduler/handle-request/SKILL.md`'s (now `.claude/skills/scheduler-handle-request/SKILL.md`) own write-back step, since nothing told it to. Fixed 2026-08-20 by adding that section rather than leaving the requirement implicit.
      - **Upstream context (researched 2026-08-09):** this is widely reported and splits into two bugs. Subagents-vs-MCP generally: anthropics/claude-code [#30280](https://github.com/anthropics/claude-code/issues/30280) (open — skill-invoked subagents get MCP tools, directly Agent-spawned ones don't), [#25200](https://github.com/anthropics/claude-code/issues/25200) (this exact case, closed not-planned), [#13605](https://github.com/anthropics/claude-code/issues/13605), [#13254](https://github.com/anthropics/claude-code/issues/13254) (`run_in_background: false` restores MCP access). Cloud scheduled tasks specifically: [#42033](https://github.com/anthropics/claude-code/issues/42033), [#43397](https://github.com/anthropics/claude-code/issues/43397), [#42522](https://github.com/anthropics/claude-code/issues/42522), [#45306](https://github.com/anthropics/claude-code/issues/45306), [#35899](https://github.com/anthropics/claude-code/issues/35899) (connectors stay dead until a user message "warms" the session). Worth adding this repo's isolated repro to #30280, the one still open.
2. **`<domain>/CONTEXT.md`** — format rules and domain preferences, single source of truth per the no-duplication rule.
3. **`.claude/skills/<domain>-<mode>/SKILL.md`** — one skill file per mode, with a domain-prefixed skill `name:` (e.g. `kid-admin-weekly-digest`) so mode names don't collide across domains. `.claude/skills/` is Claude Code's actual skill-discovery path — a skill living anywhere else is unreachable by name via the Skill tool (see the resolved skill-discovery issue below), so every mode skill lives here, not under its domain folder. Each ends its output with the reply text, optionally trailed by `[WARNING: <detail>]` or `[ERROR: <detail>]` per `robot/logging.md`.
4. Register the domain in the orchestrator's routing table and domain-locations table (`.claude/skills/r-orchestrator/SKILL.md`) and in this file's Domains table.

A domain can also have internal (non-mode) skills that aren't directly nameable by the orchestrator — e.g. `.claude/skills/fitness-hevy-sync/SKILL.md` (invoked only by `fitness-weekly-review` to keep the Hevy API's mechanics out of that skill's own file) or `.claude/skills/kid-admin-email-scan/SKILL.md` (invoked by all three of kid-admin's other modes to keep the Gmail search/classify logic in one place). These still get a domain-prefixed `name:` (collision-avoidance still applies) but aren't listed as a "mode" anywhere the orchestrator routes to. Whether an internal skill also emits its own `[WARNING:]`/`[ERROR:]` marker (per `robot/logging.md`) or returns bare structured data for its caller to translate is a per-skill choice, not a fixed rule.

Some internal skills are themselves backed by a script, rather than Claude re-deriving multi-step logic from prose each run — everything else in this repo is Claude following the `.md` specs above. A script lives alongside the skill it backs (e.g. `hevy_sync.py` next to `SKILL.md` in `.claude/skills/fitness-hevy-sync/`), not in a central location, so the pairing is obvious from the folder. `robot/scripts/` holds the one exception: scripts that back robot-level infrastructure rather than any single domain (see [robot/ folder](#robot-folder) below).

**Resolved 2026-08-19 — skill-discovery collisions:** fitness's five mode/internal skills were relocated from `fitness/<mode>/SKILL.md` to `.claude/skills/fitness-<mode>/SKILL.md` on 2026-08-09 as an experiment, on the theory that `.claude/skills/` is Claude Code's actual skill-discovery path and skills living elsewhere are reachable by name only on a best-effort basis. The experiment is now conclusive: fitness logged zero Skill-tool collisions afterward, while scheduler and kid-admin — whose mode skills still lived under `scheduler/<mode>/` and `kid-admin/<mode>/` — logged four more incidents through 2026-08-17 (`scheduler`/`scheduler-invite-check` served as the wrong bundled skill on 08-06/08-09/08-10; `kid-admin-*` returning "Unknown skill" on 08-17). Confirmed directly in-session: a live "available skills" listing showed all five `fitness-*` skills resolvable by name and none of the eight `scheduler-*`/`kid-admin-*` skills, despite identical, valid, domain-prefixed `name:` frontmatter on all of them — the only difference was folder location. On 2026-08-19, `scheduler/` and `kid-admin/`'s mode skills, plus the robot-level `r-orchestrator`, `memory-consolidate`, and `r-messenger` skills (same unregistered-location problem, independent of any bundled-name collision), were all migrated under `.claude/skills/` to close this out. This is now the standard pattern for every skill in the repo — not an exception or an open experiment.

One deliberate exception to point 3: the `memory-consolidate` mode isn't a domain-prefixed skill file — every domain invokes the same shared `.claude/skills/memory-consolidate/SKILL.md`, parameterized by domain name, to avoid a near-duplicate copy per domain. See `robot/memory.md`.

Every domain now follows the identical shape: `.claude/agents/<domain>.md` (or `r-scheduler.md` for scheduler) + `<domain>/CONTEXT.md` (+ any reference docs) + `.claude/skills/<domain>-<mode>/SKILL.md` per mode. Fitness was first to this shape (2026-08-09); scheduler and kid-admin joined it 2026-08-19 — see the resolved skill-discovery note above.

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
| `.claude/skills/r-orchestrator/SKILL.md` | Central orchestrator — routes all requests, owns all outbound sends (via `r-messenger`) and all interaction logging — relocated from `robot/r-orchestrator/` 2026-08-19, see the resolved skill-discovery note under [Domain skill pattern](#domain-skill-pattern) |
| `.claude/skills/r-messenger/SKILL.md` | Messenger inbound poll + send skill — channel-agnostic by design; see the file's own note for the current channel — relocated from `robot/r-messenger/` 2026-08-19 |
| `.claude/skills/memory-consolidate/SKILL.md` | Shared memory-promotion skill, invoked by every domain agent's `memory-consolidate` mode (see [Domain skill pattern](#domain-skill-pattern)) — relocated from `robot/memory-consolidate/` 2026-08-19 |
| `robot/whatsapp-skill/SKILL.md` | Previous WhatsApp inbound poll skill — inert rollback |
| `robot/scripts/warning_digest.py` | Backs the weekly warning-digest check — see `robot/logging.md` → Flagging |
| `robot/drive-state-io.md` | Canonical Drive state read/update/create procedure — every domain's state I/O points here |
| `robot/scripts/drive_client.py` | Direct (non-MCP) Drive API v3 script backing `robot/drive-state-io.md` — importable module and CLI both |
| `robot/scripts/requirements.txt` | Single source of truth for Python deps needed by any script under `robot/` or `.claude/skills/*/` — installed by `.claude/hooks/session-start.sh` |
| `.claude/hooks/session-start.sh` | SessionStart hook: provisions a venv from `robot/scripts/requirements.txt` and puts it on `PATH`, so every domain's Bash steps get working Python deps without a per-step `pip install` (the system's Debian-managed `cryptography`/`cffi` is broken and silently breaks a bare `pip install google-auth requests` into system site-packages — see `robot/drive-state-io.md`) |

**Naming note:** this environment ships a bundled, first-party `anthropic-skills` plugin with generic skills of its own — including ones named `orchestrator`, `scheduler`, `morning`, `schedule`, `whatsapp-inbound-poll`, and `consolidate-memory`. A same-named repo skill or agent is ambiguous to the Skill tool's name-based lookup and can silently resolve to the bundled generic version instead of this repo's own, even when the calling prompt references the repo file by path (confirmed: the `orchestrator` skill collided this way in practice — the bundled version was served instead of `robot/orchestrator/SKILL.md`, missing this repo's kid-admin routing, logging, and diary hand-off). The fix is an `r-` prefix on any identifier that actually collides: the orchestrator skill was renamed to `name: r-orchestrator` (now `.claude/skills/r-orchestrator/SKILL.md`), and `.claude/agents/scheduler.md` was renamed to `.claude/agents/r-scheduler.md` with `subagent_type: 'r-scheduler'`. `r-messenger` (now `.claude/skills/r-messenger/SKILL.md`, replacing `whatsapp-inbound-poll`) was given the same prefix proactively during its own build, for the same reason. Apply the same prefix to any future skill/agent name if it turns out to collide — most repo names (the domain-prefixed mode skills, `kid-admin`, `fitness`) don't and don't need it. This name-prefix fix and the skill-*location* fix below address two distinct causes of the same symptom — see the next paragraph.

**Resolved 2026-08-19 — the `r-` rename alone didn't reliably close the collision.** It closes it for anything that names the skill by its exact renamed identifier (an Agent-tool `subagent_type`, a Skill-tool call by exact `name:`). It did **not** reliably close it for a plain-prose cross-reference: `robot/r-messenger/SKILL.md` Step 4 named the correct renamed path via a bare "Read and follow `<path>`" instruction, yet a Routine run on 2026-08-05 still got the bundled generic `orchestrator` skill served for that step. The mitigation adopted at the time was to bypass the Skill tool entirely for these cross-references — "use the Read tool on the literal path... don't invoke via the Skill tool" — in `robot/r-messenger/SKILL.md` Step 4 and the `memory-consolidate` paragraph in each `.claude/agents/*.md`.

That mitigation is now superseded and removed. The investigation that produced the [Domain skill pattern](#domain-skill-pattern) skill-discovery fix above established that `r-orchestrator`, `memory-consolidate`, and `r-messenger` all lived outside `.claude/skills/` at the time — the same unregistered-location problem `scheduler`/`kid-admin` had, independent of any bundled-name collision. All three were relocated under `.claude/skills/` on 2026-08-19, and the Read-literal-path workarounds were replaced with plain Skill-tool invocations by name. This is unverified against a live Routine run as of this writing — if the wrong-skill failure recurs on `r-orchestrator` or `memory-consolidate` even after relocation, that would mean the semantic-pull failure mode described above is a distinct, still-open bug rather than fully explained by registration path, and the Read-literal-path mitigation should be restored for those two specifically pending further investigation.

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
- **How reads/writes actually work — mechanics, credential, and the read/update/create procedure every domain follows — is documented once, in `robot/drive-state-io.md`.** In short: a direct (non-MCP) Google Drive API v3 script (`robot/scripts/drive_client.py`) handles read and in-place update for every existing file; the Drive MCP connector's `create_file` tool is kept only for genuine first-time file creation, which a GCP service account structurally can't do on a personal Google account (see that file for why).

Domain-specific context that shouldn't rely on conversational memory (e.g. kids' school structure, current training programme) is stored as files in the relevant domain folder in this repo, not in Drive.
