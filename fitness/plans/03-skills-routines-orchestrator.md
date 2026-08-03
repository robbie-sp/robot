# Plan 3 — Skills, routine, and orchestrator wiring

**Status:** superseded by actual implementation (2026-08-03) — kept as historical record, not an execution guide. This plan predates two changes: (1) it was executed for Hevy only, not Garmin (Plan 2 still not built); (2) it was written against the old monolithic-`SKILL.md`-read-inline pattern, before `scheduler` (and then `fitness`) moved to the real subagent-persona structure (`.claude/agents/<domain>.md` + per-mode skill files, see `robot/ARCHITECTURE.md` → Domain skill pattern). Where this plan says `fitness/SKILL.md` or `scheduler/SKILL.md`, the actual repo has `.claude/agents/fitness.md` + `fitness/{weekly-review,propose-week,handle-request}/SKILL.md` (and the scheduler equivalent) instead. Read the live files, not this plan, for current behaviour.
**Goal:** the fitness domain skill itself — weekly coaching messages, the session-proposal → scheduler hand-off, and Drive-backed training log state — consuming Plans 1 & 2's data-pull recipes as a documented input rather than re-deriving them.

This file is self-contained — a fresh session can execute it without the conversation that produced it. Read the linked files below, not this summary alone. If [Plan 1](01-hevy-integration.md) and/or [Plan 2](02-garmin-integration.md) haven't landed yet when this runs, stub their data-pull steps with a clear TODO rather than blocking on them — the skill/routine/orchestrator structure doesn't depend on the pulls actually working yet.

## Read first

- [`scheduler/SKILL.md`](../../scheduler/SKILL.md) and [`scheduler/CONTEXT.md`](../../scheduler/CONTEXT.md) — the structural pattern this plan mirrors (modes table, message-format conventions, "domain skills never send WhatsApp directly" rule)
- [`robot/orchestrator/SKILL.md`](../../robot/orchestrator/SKILL.md) — the routing table this plan extends
- [`robot/ARCHITECTURE.md`](../../robot/ARCHITECTURE.md) — domain section, persistent-state section, and routines table, all updated by this plan
- All of `fitness/01-assessment.md` through `fitness/06-tooling-notes.md`, and `fitness/CLAUDE.md` (being merged/deleted, see below)
- [`fitness/plans/01-hevy-integration.md`](01-hevy-integration.md) and [`fitness/plans/02-garmin-integration.md`](02-garmin-integration.md) — the data-pull recipes to consume

## File changes

### 1. `fitness/CONTEXT.md` (new)

Replaces `fitness/CLAUDE.md` as the domain's single entry-point file — merge `CLAUDE.md`'s "quick facts / files / open items" content in, nothing should live in both (repo rule: no information duplication). Contains:
- Quick-facts summary (merged from current `fitness/CLAUDE.md`)
- File index (`01-assessment.md` through `06-tooling-notes.md`) with an updated open-items list
- Data sources & auth: the Hevy recipe from Plan 1, the Garmin recipe from Plan 2
- Training log schema (below)
- Message templates and analysis rules (below)

**Delete `fitness/CLAUDE.md`** once merged. **Repoint `fitness/00-README.md`** (currently "Superseded by `CLAUDE.md` in this folder") to `CONTEXT.md`.

### 2. `fitness-log.json` in Drive

One file, same create-new + read-latest pattern as `scheduler-state.json` (`robot/ARCHITECTURE.md` → Persistent state).

**Update from Plan 1 (confirmed live 2026-08-02):** Hevy's refresh token **rotates on every use** — a static Routine env var can't hold it, since the routine has no way to write back to the Environment settings UI. This file needs a `hevy_auth` block so the routine can read the last-saved pair and persist the newly-rotated one after every refresh:

```json
"hevy_auth": {"access_token": "...", "refresh_token": "...", "expires_at": "2026-08-02T21:09:49.569Z"}
```

The `.env`/Routine-env-var `HEVY_ACCESS_TOKEN`/`HEVY_REFRESH_TOKEN` only seed this block on the very first run after Plan 1's one-time bootstrap — every run after that reads/writes `hevy_auth` in this file instead. Garmin (Plan 2) has no equivalent need — its email/password credentials don't rotate, so plain env vars stay sufficient there. Shape:

```json
{
  "hevy_auth": {"access_token": "...", "refresh_token": "...", "expires_at": "..."},
  "sessions": [
    {"date": "2026-08-01", "type": "run", "source": "garmin", "distance_km": 5, "time_min": 24.7, "avg_hr": 165},
    {"date": "2026-07-30", "type": "strength", "source": "hevy", "exercises": [ ]},
    {"date": "2026-07-29", "type": "football", "source": "manual", "soreness_next_day": 4, "knee_flag": "right, mild, resolved by Tue"}
  ],
  "passive_metrics": [
    {"date": "2026-08-03", "vo2max": 47, "resting_hr": 58, "sleep_score": 71}
  ],
  "pending_week_proposal": {
    "proposed_at": "2026-08-02T17:30:00Z",
    "week_of": "2026-08-10",
    "sessions": [{"day": "Tue", "date": "2026-08-11", "type": "Football"}],
    "status": "awaiting_feedback"
  }
}
```

### 3. `fitness/SKILL.md` (new)

Modes, called by the orchestrator (never invoked directly — same rule as `scheduler/SKILL.md`):

| Mode | Triggered by | What it does |
|---|---|---|
| `weekly-review` | Sunday routine | Pull last 7 days from Garmin + Hevy (Plan 1 & 2 recipes), merge into `fitness-log.json`, analyse against `02-goals-and-constraints.md` / `03-progress-markers.md`, output the coaching digest |
| `propose-week` | Runs right after `weekly-review`, same routine (like `morning-brief` auto-chains `invite-check` in scheduler) | Build next week's sessions from the fixed template in `04-weekly-plan.md`, adjusted for recent adherence/soreness; write `pending_week_proposal` to `fitness-log.json`; output the proposal message. Never touches the calendar. |
| `handle-request` | Inbound WA: fitness question, manual note, or reply to a pending proposal | (a) ad hoc Q&A; (b) log manual/subjective notes no app captures — soreness 0–10, knee flags — into `fitness-log.json`; (c) interpret feedback on `pending_week_proposal` into a final approved session list, clear the pending field, output the list for the orchestrator to hand to scheduler |

Message templates (plain text, no markdown — WhatsApp renders it literally, same rule as `scheduler/CONTEXT.md`):

**Weekly coaching digest:**
```
Training week in review ([date]–[date]):

Sessions: [n] of 4 target — [Football/Gym/MetCon/Run as applicable] ([missed: X, if any])

Conditioning: VO2max [x] ([trend]), resting HR [x] ([trend]), sleep score [x] ([trend])
[5k time if a run happened: x min, vs 26 min baseline]

Soreness/knee: [summary from this week's manual notes, or "no flags noted"]

This week's focus: [1-2 concrete suggestions]
```

Suggestion rules (put in `fitness/CONTEXT.md`):
- Sessions <3 → flag consistency, ask what got in the way
- Soreness ≥7 twice after the same session type → flag the pattern
- A knee flag logged → remind about the VMO warm-up (`fitness/05-knee-care-and-warmup.md`) / suggest mentioning it to Simon if it persists
- VO2max or resting HR trending the wrong way two pulls running → flag sleep/recovery
- A progress-marker retest due (4–8 week cadence per `03-progress-markers.md`) → prompt Rob to book it
- A failed data pull (Plan 1/2 recipe returns an error) → say so plainly, don't report partial numbers as complete

**Weekly session proposal:**
```
Proposed sessions for next week ([Mon date]–[Sun date]):

Tue – Football (evening)
Wed – Gym (Simon's SL plan + accessories)
Fri – MetCon at Crank
Sun – Run 5k

[Adjustment note if the template changed, e.g. "Suggesting 3 sessions — soreness was high after Tuesday's game."]

Look good, or want changes?
```

### 4. `robot/orchestrator/SKILL.md` (update)

- **Scheduled intents table:** add `fitness-weekly` → fitness (`weekly-review` then `propose-week`), two separate WhatsApp sends (one message per topic — existing orchestrator rule).
- **Inbound routing table:** replace the `(future) Fitness / workout question` placeholder with real rows:
  - Fitness question/note → fitness `handle-request`
  - Reply to a pending proposal → **cross-domain**: fitness `handle-request` interprets the reply into an approved session list → scheduler `handle-request` is called once per approved session to create/move it → one confirmation message summarising what got booked
- **Domain skill locations table:** add the fitness row.

### 5. `robot/ARCHITECTURE.md` (update)

- Fill in the Fitness domain section: connectors (none — credential-based unofficial pulls per Plans 1 & 2), skill/context links, state file, routine.
- Add the new routine row: `30 16 * * 0` (17:30 BST) — after the existing 2pm scheduler digest, evening per Rob's stated training-time preference, clearly separated from the calendar digest send.
- Persistent state section: add `fitness-log.json` to the file list.
- Update the "What is still to define" checklist — remove fitness once this plan lands, or narrow it to genuinely open items only.

### 6. `fitness/06-tooling-notes.md` (update)

Replace the "parked, to revisit" framing with the decided approach: no unified app; Garmin + Hevy pulled automatically via unofficial libraries into `fitness-log.json`; the fragility tradeoff stated plainly (community libraries, can break on provider-side changes as happened in March 2026, designed to degrade loudly rather than silently — see Plan 2's failure-handling design).

### No changes needed to `scheduler/SKILL.md` / `scheduler/CONTEXT.md`

`handle-request`'s existing "Add event" action already covers creating each approved session; the orchestrator does the looping, one call per session. Scheduler remains the only thing that touches the calendar, per Rob's explicit instruction.

## Verification

- Re-read all new/updated files for cross-reference consistency: links resolve, nothing duplicated between `fitness/CONTEXT.md` and the numbered `fitness/0N-*.md` files (repo rule: no information duplication).
- Confirm the proposal → feedback → scheduler-booking hand-off is coherent end-to-end by tracing it across `fitness/SKILL.md` and `robot/orchestrator/SKILL.md` — a reviewer should be able to follow one example (e.g. "looks good" reply) from inbound message to calendar event without gaps.
- Confirm `fitness/00-README.md` no longer points at a deleted `CLAUDE.md`.
