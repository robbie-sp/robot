---
name: fitness-propose-week
description: Builds next week's session proposal from the fixed weekly template, adjusted for adherence/soreness. Invoked by the fitness persona only (normally chained from fitness-weekly-review).
---

# Fitness — propose-week

Read before acting:
- Weekly template: `fitness/04-weekly-plan.md`
- Message template: `fitness/CONTEXT.md` § Message templates
- Training log state: `fitness-log.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

**Step 1 — Read state (only if not already in hand)**

If invoked standalone (not chained from `fitness-weekly-review`), read `fitness-log.json` from Drive (see `robot/ARCHITECTURE.md` → Persistent state) first.

**Step 2 — Build the proposal**

Start from the fixed template in `fitness/04-weekly-plan.md` (Football Tue, Gym Wed, MetCon Fri, Run Sun). Adjust for this week's adherence/soreness per the "flexible substitution" note in `04-weekly-plan.md` — e.g. drop to 3 sessions or swap in a HIIT/kettlebell sub if soreness was flagged high. Assign concrete dates for next Mon–Sun.

**Step 3 — Write `pending_week_proposal`**

Set `fitness-log.json`'s `pending_week_proposal` to `{"proposed_at": <now, ISO>, "week_of": <next Monday's date>, "sessions": [...], "status": "awaiting_feedback"}`. Write the file back to Drive (see `robot/ARCHITECTURE.md` → Persistent state) — when chained from `fitness-weekly-review`, this is a second write in the same run, since the proposal only exists after analysis completes.

**Step 4 — Output result**

Format per the session proposal template in `fitness/CONTEXT.md` § Message templates.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`. This is your final output — stop here.
