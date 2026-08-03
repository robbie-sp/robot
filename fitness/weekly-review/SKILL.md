---
name: fitness-weekly-review
description: Pulls Hevy strength-session history, merges it into the training log, analyses the week, and produces the coaching digest. Then runs propose-week. Invoked by the fitness persona only.
---

# Fitness — weekly-review

Read before acting:
- Data sources, training log schema, message templates, suggestion rules: `fitness/CONTEXT.md`
- Training log state: `fitness-log.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

**Step 1 — Read `fitness-log.json`** from Drive (see `robot/ARCHITECTURE.md` → Persistent state). First run (no file found): treat `hevy_auth` as missing — stop and output a plain message that Hevy needs the one-time bootstrap (`fitness/plans/01-hevy-integration.md` Step 1) before this mode can run, trailed by `[ERROR: fitness-log.json not found, Hevy not bootstrapped]`. Otherwise continue with empty `sessions`/`passive_metrics`/no `pending_week_proposal`.

**Step 2 — Run fitness-hevy-sync**

Invoke the `fitness-hevy-sync` skill via the Skill tool, passing it `hevy_auth` and the `hevy_id` values already present in `sessions`. Three outcomes:
- Success → you get back a refreshed `hevy_auth` and a list of `new_sessions` (already deduped and transformed — nothing left to do but merge). Hold both in memory (not written to Drive until Step 4, to keep this to one write).
- `{"error": "hevy_needs_rebootstrap", ...}` → Hevy is broken until Rob redoes the one-time bootstrap (`fitness/plans/01-hevy-integration.md` Step 1). Skip Step 3 and the Hevy portion of Step 5; note the failure plainly per the suggestion rules ("a failed Hevy pull... say so plainly, don't report partial numbers as complete"); carry on to Step 6 with whatever manual/Garmin data exists so the digest still sends. Hold this failure as this run's warning/error detail for Step 8.
- `{"error": "hevy_pull_failed", ...}` → same handling as above, but if a `hevy_auth` was also returned (the token refresh itself succeeded before a later step failed), still persist that refreshed pair in Step 4 even though there's no new session data this run.

**Step 3 — Merge new sessions** (only if Step 2 returned `new_sessions`)

Append them to `sessions` as-is — `fitness-hevy-sync` already deduped and transformed them.

**Step 4 — Write `fitness-log.json`**

Write the file back to Drive (see `robot/ARCHITECTURE.md` → Persistent state) with: `hevy_auth` updated to the refreshed pair (Step 2), `sessions` extended with the new entries (Step 3), everything else unchanged. Do this even if Step 2/3 failed, as long as anything changed — otherwise skip the write.

**Step 5 — Analyse**

Against `fitness/02-goals-and-constraints.md` and `fitness/03-progress-markers.md`, apply the suggestion rules in `fitness/CONTEXT.md` § Suggestion rules to this week's sessions (Hevy + any manual entries from `handle-request`). Garmin-dependent rules (VO2max/resting HR trend) don't apply yet — skip them, don't fabricate.

**Step 6 — Format the weekly coaching digest**

Follow the digest template in `fitness/CONTEXT.md` § Message templates exactly, omitting the Conditioning line entirely (no Garmin data yet).

**Step 7 — Run propose-week**

Invoke the `fitness-propose-week` skill via the Skill tool, reusing the `fitness-log.json` state already in hand rather than having it re-read. Collect its output as a separate item.

**Step 8 — Output result**

Output the weekly coaching digest text, then the session proposal from Step 7, as two clearly separated items — the orchestrator sends these as separate WhatsApp messages (one per topic, per orchestrator rules).

If something was degraded but this completed (e.g. Step 2's `hevy_pull_failed`), end with `[WARNING: <detail>]`. If it did not complete (e.g. Step 1's missing state, or Step 2's `hevy_needs_rebootstrap`), end with `[ERROR: <detail>]` instead. See `robot/logging.md`. This is your final output — stop here.
