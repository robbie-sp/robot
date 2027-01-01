---
name: fitness-weekly-review
description: Pulls Hevy strength-session history and Garmin run/ride activities plus passive metrics, merges them into the training log, analyses the week, and produces the coaching digest. Then runs propose-week.
---

# Fitness — weekly-review

Read before acting:
- Data sources, training log schema, message templates, suggestion rules: [CONTEXT.md](../../CONTEXT.md)
- Training log: `fitness-log.json` ([legacy README](../../../README.md#state-and-credentials))

**Step 1 — Read the training log.** With no log, Hevy needs its bootstrap ([CONTEXT.md](../../CONTEXT.md#hevy-strength-sessions)): say so and stop. A missing `garmin_auth` is not fatal, since the pull logs in with the credentials.

**Step 2 — Pull** with `hevy_sync.py` and `garmin_sync.py`. A source that fails is left out and the digest still goes, saying so plainly. Keep a refreshed auth value even when that source's data pull failed.

**Step 3 — Merge** the new sessions into `sessions` and the Garmin metrics into `passive_metrics`. Both scripts deduplicate already.

**Step 4 — Write the log** once, if anything changed, auth values included.

**Step 5 — Analyse** this week's sessions (pulled and manual) and metrics against the [goals](../../02-goals-and-constraints.md) and [progress markers](../../03-progress-markers.md), using the suggestion rules in [CONTEXT.md](../../CONTEXT.md#suggestion-rules-for-the-digests-this-weeks-focus-line).

**Step 6 — Send the weekly coaching digest** from the [template](../../CONTEXT.md#message-templates).

**Step 7 — Propose next week** ([propose-week](../propose-week/SKILL.md)), as a separate message.
