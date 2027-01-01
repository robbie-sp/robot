# Fitness Domain Context

Training data sources, the training log schema, message templates and suggestion rules. The procedures are in [`skills/`](skills/). The data pulls are [`hevy_sync.py`](hevy_sync.py) and [`garmin_sync.py`](garmin_sync.py): each reads its auth and known ids from the training log, prints new data and a refreshed auth value as JSON, and leaves the write to its caller.

Baseline stats, current activity, knee status, goals, and constraints all live in `01-assessment.md` and `02-goals-and-constraints.md` (see File index below) — read those rather than expecting a summary here, so there's exactly one copy to keep current.

## Files

- [`01-assessment.md`](01-assessment.md): baseline stats, current activity, knee status
- [`02-goals-and-constraints.md`](02-goals-and-constraints.md): goals, constraints, headline target (Hyrox)
- [`03-progress-markers.md`](03-progress-markers.md): what is tracked and how often
- [`04-weekly-plan.md`](04-weekly-plan.md): the agreed repeatable weekly structure
- [`05-knee-care-and-warmup.md`](05-knee-care-and-warmup.md): MRI findings, physio programs, VMO warm-up

## Known gaps

- Hevy's set data has no left/right leg field, so the SL curl split in [`03-progress-markers.md`](03-progress-markers.md) needs the owner's recall.
- A strength session recorded on both Hevy and the Garmin watch lands in `sessions` twice, so session counts double-count until the pair is merged.

---

## Data sources & auth

### Hevy (strength sessions)

The undocumented `api.hevyapp.com` API (the official one needs Hevy Pro, which the owner does not want to require), called by [`hevy_sync.py`](hevy_sync.py).

**Auth.** The refresh token rotates on every use, so it lives in `hevy_auth` in the training log and each pull writes the new pair back. Anything else using the account's session (browsing hevy.com) makes the stored pair stale, reported as `InvalidRefreshToken`. To bootstrap or repair it: log into hevy.com, copy the `auth2.0-token` cookie (URL-encoded JSON of `access_token`, `refresh_token`, `expires_at`) into `hevy_auth`.

**API behaviour.**
- It accepts the web convention (`Authorization: Bearer`, `x-api-key: shelobs_hevy_web`, `hevy-platform: web`) and rejects these tokens with the mobile one.
- No single endpoint returns the full history: `feed_workouts_paged` (recent) and `workouts_batch/0` (older) overlap by one and are deduplicated by `id`.
- An expired access token is `401 AccessTokenExpired`; a dead refresh token is `401 InvalidRefreshToken` and needs the bootstrap again.

**Transform.** Each Hevy workout → one `sessions` entry, dropping social/media fields (`like_count`, `comments`, `image_urls`, etc.):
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
`hevy_id` deduplicates overlapping history.

### Garmin (passive metrics and run/ride activities)

The `garminconnect` PyPI package, called by [`garmin_sync.py`](garmin_sync.py). It is an unofficial client and can break when Garmin changes its bot detection.

**Auth.** `client.dumps()` gives a small token string, kept as `garmin_auth` in the training log; `login(tokenstore=…)` resumes it without using the password. A rejected token falls back to `GARMIN_EMAIL`/`GARMIN_PASSWORD`, so nothing needs re-bootstrapping; `GarminAuthRejected` means both failed. The mobile login strategies are often rate limited (429) and the library falls through to another.

**Data.** `get_activities_by_date` (last 7 days), `get_stats` (`restingHeartRate`), `get_sleep_data` (`dailySleepDTO.sleepScores.overall.value`). VO2max comes from the latest run's `vO2MaxValue`, since `get_max_metrics` returns nothing. Every activity becomes a session, including watch strength sessions, for their heart rate and duration. Running, cycling and cardio types map to `run`, `ride` and `cardio`; others keep Garmin's `typeKey`.

**Transform.** Each qualifying activity → one `sessions` entry:
```json
{
  "date": "<activity.startTimeLocal, date part>",
  "type": "run",
  "source": "garmin",
  "garmin_id": 12345678901,
  "distance_km": 4.95,
  "time_min": 26.9,
  "avg_hr": 153.0
}
```
`garmin_id` deduplicates overlapping history. Passive metrics → one `passive_metrics` entry per run (only fields actually returned are included, nothing fabricated):
```json
{"date": "2026-08-03", "resting_hr": 47, "sleep_score": 80, "vo2max": 48.0}
```

---

## Training log schema — `fitness-log.json` (Drive, `Robot State` folder)

```json
{
  "hevy_auth": {
    "access_token": "...",
    "refresh_token": "...",
    "expires_at": "2026-08-02T21:09:49.569Z"
  },
  "garmin_auth": "<tokenstore JSON string from garminconnect's client.dumps()>",
  "sessions": [
    {"date": "2026-08-02", "type": "strength", "source": "hevy", "hevy_id": "...", "exercises": [ ]},
    {"date": "2026-08-01", "type": "run", "source": "garmin", "garmin_id": 12345678901, "distance_km": 4.95, "time_min": 26.9, "avg_hr": 153.0},
    {"date": "2026-07-29", "type": "football", "source": "manual", "soreness_next_day": 4, "knee_flag": "right, mild, resolved by Tue"}
  ],
  "passive_metrics": [
    {"date": "2026-08-03", "vo2max": 48.0, "resting_hr": 47, "sleep_score": 80}
  ],
  "pending_week_proposal": {
    "proposed_at": "2026-08-02T17:30:00Z",
    "week_of": "2026-08-10",
    "sessions": [{"day": "Tue", "date": "2026-08-11", "type": "Football"}],
    "status": "awaiting_feedback"
  }
}
```

`garmin_auth` is a single opaque string (not an object like `hevy_auth`) — pass it straight through to `garmin_sync.py` unmodified, don't parse it. `sessions` can have `source: "hevy"` / `source: "garmin"` (both automatic) or `source: "manual"` (logged via `handle-request` — football, soreness notes, knee flags; nothing else captures these). `vo2max` in a `passive_metrics` entry may be absent on any given pull (only present when a recent run had one attached) — never fabricate it.

---

## Message templates

Plain text, no markdown (as the [scheduler](../scheduler/CONTEXT.md#message-style)).

**Weekly coaching digest:**
```
Training week in review ([date]–[date]):

Sessions: [n] of 4 target — [Football/Gym/MetCon/Run as applicable] ([missed: X, if any])

Conditioning: VO2max [x] ([trend]), resting HR [x] ([trend]), sleep score [x] ([trend])
[5k time if a run happened: x min, vs 26 min baseline]

Soreness/knee: [summary from this week's manual notes, or "no flags noted"]

This week's focus: [1-2 concrete suggestions]
```
Omit the Conditioning line entirely (don't print blanks or "N/A") only if this run's Garmin pull failed or returned no metrics — otherwise include it, using whichever of VO2max/resting HR/sleep score were actually returned (VO2max in particular may be genuinely absent some weeks).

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

## Suggestion rules (for the digest's "This week's focus" line)

- Sessions <3 → flag consistency, ask what got in the way
- Soreness ≥7 twice after the same session type → flag the pattern
- A knee flag logged → remind about the VMO warm-up ([warm-up](05-knee-care-and-warmup.md)) / suggest mentioning it to Simon if it persists
- A progress-marker retest due (4–8 week cadence per [progress markers](03-progress-markers.md)) → prompt Rob to book it
- A failed Hevy pull (`AccessTokenExpired`/`InvalidRefreshToken` not resolved by refresh, or any other error) → say so plainly, don't report partial numbers as complete
- A failed Garmin pull (`GarminAuthRejected`, or any other error) → same rule, say so plainly
- VO2max or resting HR trending the wrong way two pulls running → flag sleep/recovery
