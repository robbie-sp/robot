# CLAUDE.md

This file provides guidance to Claude when working in this directory.

## What this is

Configuration and context for a personal AI steward built on Claude Code. Scheduled and background work runs as cloud Routines against this repo; no application code lives here — this folder contains domain context, skill definitions, and reference documents that inform how Claude assists with life organisation.

## Domains

```
scheduler/       # Calendar, scheduling, morning brief
kid-admin/       # School, activities, admin deadlines for the kids
fitness/         # Workouts, goals, progress tracking
robot/           # Core robot files: architecture, orchestrator, skills, cross-domain context
```

Each domain folder contains context files and skill definitions relevant to that area.

## Project rule: no information duplication

Information should live in exactly one place. Do not repeat content across files — reference it instead. The only exception is routing information (e.g. a chat ID or file path needed to make an API call or read the right file).

Examples:
- Messenger send mechanics, bot setup, channel conventions → `robot/telegram.md` only (current channel; the skill that reads it, `robot/r-messenger/SKILL.md`, is channel-agnostic by design)
- Calendar format rules, highlight criteria → `scheduler/CONTEXT.md` only
- Full architecture and request flow → `robot/ARCHITECTURE.md` only
- Skills should reference context files, not restate their contents

When adding content, ask: does this already exist somewhere? If yes, reference it.

---

## How requests flow

All requests go through a central orchestrator. Never bypass it.

```
Messenger message / scheduled task
        ↓
  Orchestrator (robot/orchestrator/SKILL.md)
        ↓
  Domain skill (scheduler/, kid-admin/, fitness/)
        ↓
  Orchestrator sends reply via r-messenger
```

Domain skills return content — they do not send messenger messages directly.

## robot/ subfolder

The `robot/` subfolder is where core robot files live:

```
robot/
├── ARCHITECTURE.md         # Platform decisions, full request flow, domain structure
├── telegram.md             # Telegram channel setup and conventions (active channel)
├── whatsapp.md             # Previous channel (WhatsApp/Whapi) — inert rollback, not referenced by live routing
├── logging.md              # Interaction log schema and Drive append mechanics
├── memory.md               # Domain memory: MEMORY.md capture, monthly CONTEXT.md promotion via PR
├── orchestrator/           # Central orchestrator skill
│   └── SKILL.md
├── memory-consolidate/     # Shared memory-promotion skill, used by every domain persona
│   └── SKILL.md
├── r-messenger/            # Messenger inbound poll + send skill — channel-agnostic by design, active
│   ├── SKILL.md
│   └── evals/evals.json
└── whatsapp-skill/         # Previous WhatsApp inbound poll skill — inert rollback
    ├── SKILL.md
    └── evals/evals.json
```

Persistent state (messenger polling cursor, scheduler invite tracking, etc.) lives in Google Drive, not as files in this repo — see `robot/ARCHITECTURE.md` → Persistent state. Don't look for local state files. Same for each domain's short-term memory (`<domain>-memory.md`) — see `robot/memory.md`.

When Rob says "robot" in conversation, he means this subfolder (not the project root).

## scheduler/ subfolder

```
scheduler/
├── CONTEXT.md              # Domain context: calendar prefs, format rules, highlight criteria
├── morning-brief/SKILL.md
├── invite-check/SKILL.md
├── weekly-digest/SKILL.md
└── handle-request/SKILL.md
```

Scheduler is invoked as a subagent persona (`.claude/agents/scheduler.md`), not read inline — this is the pattern every domain follows. See `robot/ARCHITECTURE.md` → Domain skill pattern.

Invite tracking state also lives in Google Drive, not as a local file — see `robot/ARCHITECTURE.md` → Persistent state.

## kid-admin/ subfolder

```
kid-admin/
├── CONTEXT.md              # Domain context: kids, schools, clubs, classification rules, formats
├── daily-brief/SKILL.md
├── weekly-digest/SKILL.md
├── handle-request/SKILL.md
├── email-scan/SKILL.md     # Internal scan/classify skill, not an orchestrator-facing mode
└── evals/evals.json
```

Kid-admin is invoked as a subagent persona (`.claude/agents/kid-admin.md`), same pattern as scheduler. See `robot/ARCHITECTURE.md` → Domain skill pattern.

Scan state (`kid-admin-state.json`, tracking already-flagged items) lives in Google Drive, not as a local file — see `robot/ARCHITECTURE.md` → Persistent state. Diary-worthy items are handed to the scheduler persona via the orchestrator rather than kid-admin touching the calendar itself — see `kid-admin/CONTEXT.md` → Diary hand-off protocol.

## fitness/ subfolder

```
fitness/
├── CONTEXT.md              # Domain context: data sources, training log schema, message templates
├── 01-assessment.md through 06-tooling-notes.md   # Baseline, goals, weekly plan, knee care, tooling notes
├── weekly-review/SKILL.md
├── propose-week/SKILL.md
├── handle-request/SKILL.md
├── hevy-sync/SKILL.md      # Internal data-pull skill, not an orchestrator-facing mode
└── plans/                  # Historical build plans, not needed for day-to-day operation
```

Fitness is invoked as a subagent persona (`.claude/agents/fitness.md`), same pattern as scheduler. See `robot/ARCHITECTURE.md` → Domain skill pattern.

Training log state (`fitness-log.json`, including rotating Hevy auth tokens) lives in Google Drive, not as a local file — see `robot/ARCHITECTURE.md` → Persistent state.

## How to use this

When working on a task in a specific domain, read the relevant folder's context files first. They capture the current state, preferences, and structure for that area.

The full architecture is in [`robot/ARCHITECTURE.md`](robot/ARCHITECTURE.md).
