# Architecture

> Captures the platform decisions and domain structure for this personal AI steward. Updated as decisions are made.

---

## Platform

**Claude Cowork + Dispatch** (Anthropic, research preview — Pro/Max plan)

| Capability | How it is provided |
|---|---|
| Phone interface | Claude Dispatch — persistent thread synced between Claude mobile app and desktop |
| Desktop execution | Cowork session on Windows desktop (must be awake, Claude Desktop open) |
| Persistent memory | Cowork's built-in memory system |
| Scheduled tasks | Cowork scheduler — cron-style recurring tasks |
| Google Calendar | Google Calendar MCP connector (connected) |
| Gmail | Gmail MCP connector (connected) |
| WhatsApp | Blueticks MCP connector (`https://api.blueticks.co/mcp`, connected) |

---

## Request flow

All requests — whether inbound from Rob via WhatsApp or triggered by a scheduled task — flow through a central orchestrator before reaching any domain skill.

```
Inbound WhatsApp messages
        ↓
  WA Polling task (every 10min)
        ↓
  whatsapp-inbound-poll skill
  [thin reader: fetches messages, passes to orchestrator, writes state]
        ↓
┌───────────────────────────────────┐
│          ORCHESTRATOR             │
│  robot/orchestrator/SKILL.md      │
│  • Routes by intent               │
│  • Owns all WhatsApp sends        │
│  • Handles cross-domain requests  │
└──────────────┬────────────────────┘
               │
    ┌──────────┴──────────┐
    ↓                     ↓
Scheduler skill     [Future skills]
scheduler/          kids-admin/
SKILL.md            fitness/
```

Scheduled task triggers also route through the orchestrator:

```
Scheduled task fires
        ↓
  Orchestrator (triggered with intent: "morning-brief", "weekly-digest", etc.)
        ↓
  Appropriate domain skill
        ↓
  Orchestrator sends WhatsApp reply
```

Domain skills **never send WhatsApp messages directly**. They return content to the orchestrator, which handles all outbound communication.

---

## Interface

1. **WhatsApp** (primary mobile channel) — robot sends proactive messages (morning briefs, reminders, confirmations) to Rob's WhatsApp. Rob can reply with instructions or questions. Polling via scheduled task checks for inbound messages. See `whatsapp.md` for channel setup.
2. **Claude Dispatch** — messages from the Claude mobile app routed to Cowork desktop. Secondary to WhatsApp once Blueticks is active.
3. **Cowork desktop** — direct access when at the computer.

Consequential actions (calendar events, emails sent) follow Cowork's native confirmation model — Claude proposes, user approves. Exception: invite accept/decline responses — these are acted on immediately and the result is reported to Rob.

---

## Domains

### Scheduler (`scheduler/`)

Calendar awareness, event management, reminders.

- **Connectors:** Google Calendar (primary calendar only)
- **Skill:** `scheduler/SKILL.md`
- **Context:** `scheduler/CONTEXT.md`
- **State:** `scheduler/state.json` (tracks invite IDs already surfaced to Rob)
- **Scheduled tasks:**
  - Morning brief + invite check — weekdays 7:30am, weekends 8:30am
  - Weekly digest — Sundays 2pm

**Scheduler skill modes:**

| Mode | Triggered by | What it does |
|---|---|---|
| `morning-brief` | Morning scheduled task | Today + tomorrow events: name, time, location/link. Flags back-to-backs. Then runs invite-check. |
| `invite-check` | Runs after morning-brief | Finds pending invites not yet asked about. Checks for conflicts. Asks Rob to accept/decline via WA. |
| `weekly-digest` | Sunday 2pm task | Following week summary: early starts (<9am), evening events (>7pm), back-to-back days, key all-day events. |
| `handle-request` | Inbound WA scheduling ask | Find free slots, create/reschedule/delete events, answer availability questions. |

Invite responses ("accept"/"decline") are routed via orchestrator → scheduler, acted on immediately, result reported.

### Kids admin (`kid-admin/`)

School, activities, and administrative deadlines.

- **Status:** Domain identified. Content and behaviours not yet defined.
- **Open questions:** What needs tracking? Is there a source calendar to pull from?

### Fitness (`fitness/`)

Workout logging, goals, progress.

- **Status:** Domain identified. Content and behaviours not yet defined.
- **Open questions:** What apps/data sources are in use? What does useful tracking look like?

---

## Skills

| Skill | Location | Role |
|---|---|---|
| `whatsapp-inbound-poll` | `robot/whatsapp-skill/SKILL.md` | Polls WA Note to Self thread; passes new messages to orchestrator; writes state |
| `orchestrator` | `robot/orchestrator/SKILL.md` | Routes all requests to domain skills; owns all WA sends |
| `scheduler` | `scheduler/SKILL.md` | All calendar and scheduling logic |

---

## Scheduled tasks

| Task | Cron | What it does |
|---|---|---|
| WA polling | every 10 min | Runs `whatsapp-inbound-poll` → orchestrator |
| Morning brief + invite check (weekdays) | `30 7 * * 1-5` | Orchestrator → scheduler (morning-brief + invite-check) |
| Morning brief + invite check (weekends) | `30 8 * * 0,6` | Orchestrator → scheduler (morning-brief + invite-check) |
| Sunday weekly digest | `0 14 * * 0` | Orchestrator → scheduler (weekly-digest) |

---

## Memory and context

Cowork's memory system provides continuity across sessions. Domain-specific context that shouldn't rely on conversational memory (e.g. kids' school structure, current training programme) is stored as files in the relevant domain folder.

---

## What is still to define

- [ ] Kids admin: content, behaviours, data sources
- [ ] Fitness: content, behaviours, app connectors
- [ ] Skill definitions for kids-admin and fitness domains once behaviours are agreed
