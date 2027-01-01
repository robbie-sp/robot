---
name: fitness-weekly-review
description: Pulls Hevy strength-session history and Garmin run/ride activities plus passive metrics, merges them into the training log, analyses the week, and produces the coaching digest. Then runs propose-week. Invoked by the fitness agent only.
---

# Fitness — weekly-review

Read before acting:
- Data sources, training log schema, message templates, suggestion rules: `fitness/CONTEXT.md`
- Training log state: `fitness-log.json` in Drive (see `robot/drive-state-io.md`)

**Step 1 — Read `fitness-log.json`** via Bash: `python3 robot/scripts/drive_client.py read fitness-log.json` (see `robot/drive-state-io.md`). Exit 3 (not found): Hevy needs its one-time manual bootstrap (`fitness/plans/01-hevy-integration.md` Step 1) regardless of Garmin's state — stop and output a plain message saying so, trailed by `[ERROR: fitness-log.json not found, Hevy not bootstrapped]`. Otherwise continue with empty `sessions`/`passive_metrics`/no `pending_week_proposal`/no `hevy_auth`/no `garmin_auth` for whichever are genuinely absent — `garmin_auth` missing on an otherwise-existing file is not fatal (Step 2 will attempt a fresh credential login if `GARMIN_EMAIL`/`GARMIN_PASSWORD` are available).

**Step 2 — Run the data-pull skills**

Invoke `fitness-hevy-sync` and `fitness-garmin-sync` via the Skill tool — no need to pass either `hevy_auth`/`garmin_auth` or their known-id sets, both skills self-fetch these directly from `fitness-log.json` via `robot/scripts/drive_client.py` (see each skill's own `SKILL.md`). Each returns one of three outcomes:
- Success → a refreshed auth value, plus new data already deduped and transformed (Hevy: `new_sessions`; Garmin: `new_activities` and a `passive_metrics` entry, VO2max possibly absent — never fabricated). Hold everything in memory (not written to Drive until Step 4, to keep this to one write).
- `{"error": "<source>_needs_rebootstrap", ...}` → that source is broken until Rob acts — Hevy needs its one-time manual bootstrap redone (`fitness/plans/01-hevy-integration.md` Step 1); Garmin means a dead/changed password or a new MFA requirement it can't complete interactively (`fitness/plans/02-garmin-integration.md`). Skip that source's contribution to Step 3 and Step 5; note the failure plainly per the suggestion rules ("a failed Hevy/Garmin pull... say so plainly, don't report partial numbers as complete"); carry on with whatever else exists so the digest still sends. Hold the failure as this run's warning/error detail for Step 8 (combine details if both sources fail).
- `{"error": "<source>_pull_failed", ...}` → same handling, but transient/unknown rather than a hard block — if a refreshed auth also came back, still persist it in Step 4 even though there's no new data from that source this run.

**Step 3 — Merge new sessions and metrics** (only for whichever of Step 2's two calls succeeded)

Append Hevy's `new_sessions` and Garmin's `new_activities` to `sessions` as-is — both sync skills already deduped and transformed them. Append Garmin's `passive_metrics` entry to `passive_metrics` (skip if that call didn't return one).

**Step 4 — Write `fitness-log.json`**

Write the merged JSON to a temp file (e.g. via Bash), then `python3 robot/scripts/drive_client.py update fitness-log.json <temp-file-path>` (see `robot/drive-state-io.md`) — always an in-place update, never a new version, since Step 1 already confirmed the file exists. Content: `hevy_auth` and `garmin_auth` updated to whatever refreshed values Step 2 returned, `sessions` and `passive_metrics` extended (Step 3), everything else unchanged. Do this even if Step 2/3 partially failed, as long as anything changed — otherwise skip the write.

**Step 5 — Analyse**

Against `fitness/02-goals-and-constraints.md` and `fitness/03-progress-markers.md`, apply the suggestion rules in `fitness/CONTEXT.md` § Suggestion rules to this week's sessions (Hevy + Garmin + any manual entries from `handle-request`) and this week's passive metrics.

**Step 6 — Format the weekly coaching digest**

Follow the digest template in `fitness/CONTEXT.md` § Message templates exactly, including the Conditioning line whenever this week's `passive_metrics` has an entry — omit that line only if the Garmin call failed and no metrics were pulled, don't print blanks or "N/A".

**Step 7 — Run propose-week**

Invoke the `fitness-propose-week` skill via the Skill tool, reusing the `fitness-log.json` state already in hand rather than having it re-read. Collect its output as a separate item.

**Step 8 — Output result**

Output the weekly coaching digest text, then the session proposal from Step 7, as two clearly separated items — the orchestrator sends these as separate messages (one per topic, per orchestrator rules).

If something was degraded but this completed (either source returned `_pull_failed`), end with `[WARNING: <detail>]` (combine details if both sources degraded). If it did not complete (Step 1's missing state, or either source returned `_needs_rebootstrap`), end with `[ERROR: <detail>]` instead. See `robot/logging.md`. This is your final output — stop here.
