---
name: fitness-propose-week
description: Builds next week's session proposal from the fixed weekly template, adjusted for adherence/soreness.
---

# Fitness — propose-week

Read before acting: the [weekly plan](../../04-weekly-plan.md), the [message template](../../CONTEXT.md#message-templates) and the training log, `fitness-log.json`.

**Step 1 — Build the proposal** from the weekly plan (Football Tue, Gym Wed, MetCon Fri, Run Sun). Adjust for this week's adherence and soreness by the plan's flexible substitution note: for example drop to 3 sessions, or swap in a HIIT or kettlebell session when soreness was high. Give each a date in next Monday to Sunday.

**Step 2 — Record it** as `pending_week_proposal`: `{"proposed_at", "week_of": <next Monday>, "sessions": [...], "status": "awaiting_feedback"}`.

**Step 3 — Send it** in the session proposal template.
