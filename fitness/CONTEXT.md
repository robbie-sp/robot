# Fitness Domain Context

Shared context for the fitness domain: the `fitness` persona (`.claude/agents/fitness.md`) and its mode skills (`fitness/{weekly-review,propose-week,handle-request}/SKILL.md`), plus the `fitness-hevy-sync` data-pull skill (`fitness/hevy-sync/SKILL.md`). Read this before running any mode — it holds Rob's training data sources, the training log schema, and format rules, so those don't get restated per-skill. Replaces the old `fitness/CLAUDE.md`.

---

## Quick facts

Rob (43M, 5'10", 75kg) is training toward **Hyrox Manchester, Jan 2027, singles** — a hybrid running + functional-strength race. A real knee condition (right worse than left: chondromalacia patellae, mild chondral damage) shapes how load is managed throughout.

- Current base: football (Tue), cycle commute (1-3x/wk), 1 gym session, 1 MetCon (Crank), 1 run/wk (5k, ~26 min); occasional HIIT/kettlebell subs when those aren't reachable
- Right knee is the bad one — avoid high patellofemoral force; VMO activation warm-up before every high-impact session
- Goals: leaner waist (not formally measured), functional strength for aging/knee health, higher aerobic ceiling, more consistency, less soreness
- Weekly structure is fixed/repeatable, not periodized — progression happens inside it (see `04-weekly-plan.md`)
- Tracking: Hevy (strength log, pulled automatically — see below) + Garmin watch (passive metrics — **not yet wired in**, see Open items)

## File index

- `01-assessment.md` — baseline: stats, current activity, knee status
- `02-goals-and-constraints.md` — goals, constraints, headline target (Hyrox)
- `03-progress-markers.md` — what's being tracked and how often
- `04-weekly-plan.md` — the agreed repeatable weekly structure
- `05-knee-care-and-warmup.md` — MRI findings, physio programs, VMO warm-up protocol
- `06-tooling-notes.md` — tracking-tool decision record (Hevy automated, Garmin pending)
- `weekly-review/SKILL.md`, `propose-week/SKILL.md`, `handle-request/SKILL.md` — the three mode skills, invoked by the `fitness` persona (`.claude/agents/fitness.md`)
- `hevy-sync/SKILL.md` — specialist skill wrapping the Hevy data pull, invoked by `fitness-weekly-review` (backed by `robot/scripts/hevy_sync.py`)
- `plans/01-hevy-integration.md` — how the Hevy data pull was built (reference/history, not needed for day-to-day operation)
- `plans/02-garmin-integration.md` — not yet executed
- `plans/03-skills-routines-orchestrator.md` — this file, `SKILL.md`, and the orchestrator/architecture wiring were built from this plan

## Open items

- **Garmin integration not built** (`plans/02-garmin-integration.md`). `weekly-review` below only pulls Hevy strength data for now — conditioning metrics (VO2max, resting HR, sleep score) and run/ride activity logging are stubbed TODOs until that plan runs.
- **SL curl left/right split can't be auto-derived from Hevy.** Hevy's set data has no side/leg field, so matching pulled sessions to Simon's right-vs-left baseline (`03-progress-markers.md`) needs Rob's manual recall, not automation.
- Tooling decision record: `06-tooling-notes.md`.

---

## Data sources & auth

### Hevy (strength sessions) — built, confirmed live 2026-08-02

Undocumented/reverse-engineered `api.hevyapp.com` API (no official API without Hevy Pro, which Rob doesn't want to require). **The actual implementation is `robot/scripts/hevy_sync.py`, run via `fitness/hevy-sync/SKILL.md`** — this section is background on how the API behaves, not a second copy of the mechanics; don't hand-run curl for this in normal operation, use the script.

**Auth model:** a one-time interactive browser login (done — see `plans/01-hevy-integration.md` Step 1) produced an initial `access_token`/`refresh_token` pair. From that point on, **all continuity lives in Drive state, not env vars** — see `hevy_auth` in the Training log schema below. The refresh token **rotates on every use**, so a static Routine environment variable can't hold it; `weekly-review` (via `hevy-sync`) reads the last-saved pair from `fitness-log.json`, refreshes, and writes the newly-rotated pair straight back. Confirmed in practice (2026-08-03): if anything else uses the account's session between runs (e.g. Rob browsing hevy.com and its background auto-refresh firing), the stored pair goes stale — surfaces as `InvalidRefreshToken`, handled the same as a dead bootstrap (re-run `plans/01-hevy-integration.md` Step 1).

Local `.env` (`HEVY_ACCESS_TOKEN`/`HEVY_REFRESH_TOKEN`) and a Routine environment variable were only ever needed to seed `hevy_auth` on the very first run — treat them as bootstrap-only, not the ongoing source of truth.

**API behaviour worth knowing** (full detail/evidence in `plans/01-hevy-integration.md`):
- Auth convention is web-flavoured (`Authorization: Bearer`, `x-api-key: shelobs_hevy_web`, `hevy-platform: web`) — the mobile-flavoured convention (`auth-token:`/`klean_kanteen_insulated`) rejects these tokens with `401`.
- No single endpoint returns full workout history — `hevy_sync.py` combines two (`feed_workouts_paged` for recent, `workouts_batch/0` for older) and dedupes by `id`, since they always overlap by one.
- Error signals are clean and catchable: expired access token → `401 AccessTokenExpired`; dead/rotated-past refresh token → `401 InvalidRefreshToken` (treat as re-bootstrap needed, not transient).

**Transform** (implemented in `hevy_sync.py`, documented here for reference) — each Hevy workout → one `sessions` entry, dropping social/media fields (`like_count`, `comments`, `image_urls`, etc.):
```json
{
  "date": "<workout.start_time, date part, UTC>",
  "type": "strength",
  "source": "hevy",
  "hevy_id": "<workout.id>",
  "exercises": [
    {"title": "<exercise.title>", "sets": [{"weight_kg": 50, "reps": 8}]}
  ]
}
```
`hevy_id` is kept so re-pulling overlapping history can dedupe against what's already in `sessions` rather than double-logging — `hevy_sync.py` takes the known-ids list as input for exactly this reason.

### Garmin (passive metrics + run/ride activities) — not built

See `plans/02-garmin-integration.md`. Until that runs, `weekly-review` should skip conditioning metrics and Garmin-sourced activity entries entirely rather than fabricate them — see the digest template below for how that's handled in the message.

---

## Training log schema — `fitness-log.json` (Drive, `Robot State` folder)

Same create-new + read-latest pattern as `scheduler-state.json` (`robot/ARCHITECTURE.md` → Persistent state).

```json
{
  "hevy_auth": {
    "access_token": "...",
    "refresh_token": "...",
    "expires_at": "2026-08-02T21:09:49.569Z"
  },
  "sessions": [
    {"date": "2026-08-02", "type": "strength", "source": "hevy", "hevy_id": "...", "exercises": [ ]},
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

`passive_metrics` stays empty until Garmin (Plan 2) is built — don't write placeholder/fabricated entries. `sessions` can have `source: "hevy"` (automatic) or `source: "manual"` (logged via `handle-request` — football, soreness notes, knee flags; nothing else captures these).

---

## Message templates

Plain text, no markdown — WhatsApp renders it literally (same rule as `scheduler/CONTEXT.md`).

**Weekly coaching digest:**
```
Training week in review ([date]–[date]):

Sessions: [n] of 4 target — [Football/Gym/MetCon/Run as applicable] ([missed: X, if any])

Soreness/knee: [summary from this week's manual notes, or "no flags noted"]

This week's focus: [1-2 concrete suggestions]
```
Omit the Conditioning line (VO2max/resting HR/sleep score/5k time) entirely until Garmin is wired in — don't print blanks or "N/A" for it, just leave it out of the message.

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

## Suggestion rules (for weekly-review's "This week's focus" line)

- Sessions <3 → flag consistency, ask what got in the way
- Soreness ≥7 twice after the same session type → flag the pattern
- A knee flag logged → remind about the VMO warm-up (`05-knee-care-and-warmup.md`) / suggest mentioning it to Simon if it persists
- A progress-marker retest due (4–8 week cadence per `03-progress-markers.md`) → prompt Rob to book it
- A failed Hevy pull (`AccessTokenExpired`/`InvalidRefreshToken` not resolved by refresh, or any other error) → say so plainly, don't report partial numbers as complete
- *(Once Garmin lands)* VO2max or resting HR trending the wrong way two pulls running → flag sleep/recovery
