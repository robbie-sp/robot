# AGENTS.md

This file orients coding agents working in this repository. It routes to the documents that hold the detail; it does not repeat them.

`CLAUDE.md` is a symlink to this file. It exists only because Claude Code's legacy routines read that name, and it goes when the domain-migration project retires them.

## What this is

Configuration and context for a personal AI steward built on Claude Code. Scheduled and background work runs as cloud Routines against this repo. Most of this folder is domain context, skill definitions, and reference documents that inform how Claude assists with life organisation; the code of the platform it is becoming lives alongside them in `platform/`, `apps/` and `deploy/`.

## Building and checking

[`README.md`](README.md) says how to set up, run and check the repository. The single check is `platform/check`.

## Platform specification

The platform this project is becoming is defined conceptually in [`context/specification.md`](context/specification.md) — Apps and their contract, Managers, Triggers, Tasks, Projects, Sessions, Policy, Capabilities and the four stores. That document is the source of truth for the domain language: it sets out what the concepts are, and deliberately says nothing about how anything is implemented. Read it before any work on the shape of the platform, and use its vocabulary rather than introducing synonyms.

How that platform is built at the highest level — what runs where, the major components, how the invariants are enforced, and how it is deployed — is in [`context/platform-architecture.md`](context/platform-architecture.md). Read it before planning any implementation work. (`robot/ARCHITECTURE.md` describes the system running today, which the platform replaces.)

The Development app, and the way all software work is done, extends both in [`context/development/specification.md`](context/development/specification.md) and [`context/development/architecture.md`](context/development/architecture.md), with the implementation decisions already taken in [`context/development/implementation-decisions.md`](context/development/implementation-decisions.md).

## Layout

```
scheduler/       # Calendar, scheduling, morning brief
kid-admin/       # School, activities, admin deadlines for the kids
fitness/         # Workouts, goals, progress tracking
robot/           # Core robot files: architecture, orchestrator, skills, cross-domain context
platform/        # Core, the new platform (Python package `core`) and its client UI
apps/            # Platform apps, one directory each (apps/development/, apps/noticeboard/ — the front door)
                 # apps/shared/ holds what apps share: the domain-request vocabulary (README.md there)
                 # apps/development/skills/ holds Development's Skills; layout rules: README.md → Skills
deploy/          # Installer and systemd user unit for running Core
```

Each domain folder (`scheduler/`, `kid-admin/`, `fitness/`) holds a `CONTEXT.md` plus any domain reference docs; the actual mode skills for all three domains live under `.claude/skills/<domain>-<mode>/`, Claude Code's own skill-discovery path — see `robot/ARCHITECTURE.md` → Domain skill pattern for what that pattern is. `robot/` holds the files that aren't specific to any one domain — see `robot/ARCHITECTURE.md` → robot/ folder for the breakdown.

Persistent state (messenger polling cursor, scheduler invite tracking, training log, etc.) lives in Google Drive, not as files in this repo — see `robot/ARCHITECTURE.md` → Persistent state for the file list, `robot/drive-state-io.md` for how reads/writes actually work. Don't look for local state files.

When Rob says "robot" in conversation, he means the `robot/` subfolder (not the project root).

## How requests flow

All requests — inbound messenger messages or a scheduled Routine trigger — go through a central orchestrator, never directly to a domain skill. Full diagram and mechanics: `robot/ARCHITECTURE.md` → Request flow.

## Project rule: no information duplication

Information should live in exactly one place. Do not repeat content across files — reference it instead. The only exception is routing information (e.g. a chat ID or file path needed to make an API call or read the right file).

Examples:
- Messenger send mechanics, bot setup, channel conventions → `robot/telegram.md` only (current channel; the skill that reads it, `.claude/skills/r-messenger/SKILL.md`, is channel-agnostic by design)
- Calendar format rules, highlight criteria → `scheduler/CONTEXT.md` only
- Full architecture, request flow, and the domain skill pattern → `robot/ARCHITECTURE.md` only
- Skills should reference context files, not restate their contents

When adding content, ask: does this already exist somewhere? If yes, reference it.

## How to use this

When working on a task in a specific domain, read that domain's `CONTEXT.md` first — it captures current state, preferences, and format rules for that area. For how the system is wired together (request flow, the domain skill pattern, routines, persistent state), read [`robot/ARCHITECTURE.md`](robot/ARCHITECTURE.md).
