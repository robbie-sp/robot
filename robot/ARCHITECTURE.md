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

## Interface

1. **WhatsApp** (primary mobile channel) — robot sends proactive messages (morning briefs, reminders, confirmations) to Rob's WhatsApp. Rob can reply with instructions or questions. Polling via scheduled task checks for inbound messages. See `whatsapp.md` for channel setup.
2. **Claude Dispatch** — messages from the Claude mobile app routed to Cowork desktop. Secondary to WhatsApp once Blueticks is active.
3. **Cowork desktop** — direct access when at the computer.

Consequential actions (calendar events, emails sent) follow Cowork's native confirmation model — Claude proposes, user approves.

---

## Domains

Three domains are defined. See each folder for detail.

### Scheduler (`scheduler/`)

Calendar awareness, event management, reminders.

- **Connectors:** Google Calendar, Gmail (both connected)
- **Goal:** Morning brief, proactive event reminders, natural-language scheduling
- **Status:** Connectors in place. Skill and scheduled task not yet created.

### Kids admin (`kid-admin/`)

School, activities, and administrative deadlines.

- **Status:** Domain identified. Content and behaviours not yet defined.
- **Open questions:** What needs tracking? Is there a source calendar to pull from?

### Fitness (`fitness/`)

Workout logging, goals, progress.

- **Status:** Domain identified. Content and behaviours not yet defined.
- **Open questions:** What apps/data sources are in use? What does useful tracking look like?

---

## Memory and context

Cowork's memory system provides continuity across sessions. Domain-specific context that shouldn't rely on conversational memory (e.g. kids' school structure, current training programme) is stored as files in the relevant domain folder.

---

## What is still to define

- [ ] Scheduler: morning brief format and timing; send output to WhatsApp
- [ ] Kids admin: content, behaviours, data sources
- [ ] Fitness: content, behaviours, app connectors
- [ ] Skill definitions for each domain once behaviours are agreed
- [ ] WhatsApp inbound polling: scheduled task to check Note to Self thread
