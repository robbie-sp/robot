# CLAUDE.md

This file provides guidance to Claude when working in this directory.

## What this is

Configuration and context for a personal AI steward built on Claude Cowork + Dispatch. No application code lives here — this folder contains domain context, skill definitions, and reference documents that inform how Claude assists with life organisation.

## Domains

```
scheduler/       # Calendar, scheduling, morning brief
kid-admin/       # School, activities, admin deadlines for the kids
fitness/         # Workouts, goals, progress tracking
robot/           # Core robot files: architecture, scripts, skills, cross-domain context
```

Each domain folder contains context files and skill definitions relevant to that area.

## robot/ subfolder

The `robot/` subfolder is where core robot files live:

```
robot/
├── ARCHITECTURE.md         # Platform decisions and domain structure
├── whatsapp.md             # WhatsApp channel setup and conventions
├── whatsapp-state.json     # Polling state (last checked, sent message IDs)
├── scripts/
│   └── package_skills.py  # Packages skill dirs into dist/*.skill files
└── whatsapp-skill/         # WhatsApp inbound poll skill
    ├── SKILL.md
    └── evals/evals.json
```

When Rob says "robot" in conversation, he means this subfolder (not the project root).

Packaged skills output to `dist/` at the project root. Run with:
```
python robot/scripts/package_skills.py
```

## How to use this

When working on a task in a specific domain, read the relevant folder's context files first. They capture the current state, preferences, and structure for that area.

The architecture overview is in [`robot/ARCHITECTURE.md`](robot/ARCHITECTURE.md) — but the context files within each domain folder are the more useful day-to-day reference.
