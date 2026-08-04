# Fitness Domain Context

Shared context for the fitness domain: the `fitness` persona (`.claude/agents/fitness.md`) and its mode skills (`fitness/{weekly-review,propose-week,handle-request}/SKILL.md`), plus the `fitness-hevy-sync` and `fitness-garmin-sync` data-pull skills (`fitness/{hevy-sync,garmin-sync}/SKILL.md`). Read this before running any mode — it holds Rob's training data sources, the training log schema, and format rules, so those don't get restated per-skill. Replaces the old `fitness/CLAUDE.md`. Also check `fitness-memory.md` (Drive, `Robot State` folder) for recent short-term notes not yet folded in here — see `robot/memory.md`.

---

## Quick facts

Rob (43M, 5'10", 75kg) is training toward **Hyrox Manchester, Jan 2027, singles** — a hybrid running + functional-strength race. A real knee condition (right worse than left: chondromalacia patellae, mild chondral damage) shapes how load is managed throughout.

- Current base: football (Tue), cycle commute (1-3x/wk), 1 gym session, 1 MetCon (Crank), 1 run/wk (5k, ~26 min); occasional HIIT/kettlebell subs when those aren't reachable
- Right knee is the bad one — avoid high patellofemoral force; VMO activation warm-up before every high-impact session
- Goals: leaner waist (not formally measured), functional strength for aging/knee health, higher aerobic ceiling, more consistency, less soreness
- Weekly structure is fixed/repeatable, not periodized — progression happens inside it (see `04-weekly-plan.md`)
- Tracking: Hevy (strength log) + Garmin (passive metrics + run/ride activities) — both pulled automatically, see below

## Learned

Facts promoted from `fitness-memory.md` via monthly consolidation (see
`robot/memory.md`). Format: `- [YYYY-MM-DD] <fact>`.

---

## File index

- `01-assessment.md` — baseline: stats, current activity, knee status
- `02-goals-and-constraints.md` — goals, constraints, headline target (Hyrox)
- `03-progress-markers.md` — what's being tracked and how often
- `04-weekly-plan.md` — the agreed repeatable weekly structure
- `05-knee-care-and-warmup.md` — MRI findings, physio programs, VMO warm-up protocol
- `06-tooling-notes.md` — tracking-tool decision record (Hevy + Garmin both automated)
- `weekly-review/SKILL.md`, `propose-week/SKILL.md`, `handle-request/SKILL.md` — the three mode skills, invoked by the `fitness` persona (`.claude/agents/fitness.md`)
- `hevy-sync/SKILL.md` — specialist skill wrapping the Hevy data pull, invoked by `fitness-weekly-review` (backed by `robot/scripts/hevy_sync.py`)
- `garmin-sync/SKILL.md` — specialist skill wrapping the Garmin data pull, invoked by `fitness-weekly-review` (backed by `robot/scripts/garmin_sync.py`)
- `plans/01-hevy-integration.md` — how the Hevy data pull was built (reference/history, not needed for day-to-day operation)
- `plans/02-garmin-integration.md` — how the Garmin data pull was built (reference/history, not needed for day-to-day operation)
- `plans/03-skills-routines-orchestrator.md` — this file, `SKILL.md`, and the orchestrator/architecture wiring were built from this plan

## Open items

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

### Garmin (passive metrics + run/ride activities) — built, confirmed live 2026-08-03

Uses the `garminconnect` PyPI package (pulls in `curl_cffi`, `requests`, `ua-generator` — no separate `garth` dependency, this package has its own auth client). **The actual implementation is `robot/scripts/garmin_sync.py`, run via `fitness/garmin-sync/SKILL.md`** — this section is background on how the library behaves, not a second copy of the mechanics.

**Auth model:** `garminconnect.Garmin(email, password).login(tokenstore=...)` tries a **cascading 5-strategy login chain** internally (mobile+cffi → mobile+requests → widget+cffi → portal+cffi → portal+requests), built specifically for resilience against the kind of Cloudflare/TLS bot-detection that broke the older `python-garminconnect`/`garth` stack in March 2026 (see `plans/02-garmin-integration.md` for that history). Confirmed live: the two mobile strategies got 429-rate-limited on every login attempted during testing, but the chain fell through automatically to a working strategy — no CAPTCHA, no manual step, login succeeded every time.

More importantly, **login supports session resume**, avoiding a password login on most runs entirely — this is the same lesson Hevy's build learned the hard way (see `plans/01-hevy-integration.md`), except here it's a first-class library feature rather than something we had to design around:
- `client.dumps()` returns a small (~2KB) JSON string (`di_token`/`di_refresh_token`/`di_client_id`). Small enough to store directly in `fitness-log.json` as `garmin_auth` — no local file, no Drive-separate blob.
- `login(tokenstore=<that string>)` resumes from it, proactively refreshing if the token's expiring soon, and **never touches the password at all** if resume succeeds — confirmed live by resuming successfully with garbage credentials sitting in the environment.
- If the cached token is rejected (expired, revoked, or "poisoned" by an incompatible API tier), `login()` **self-heals automatically** with a fresh credential login using whatever `email`/`password` were passed to the constructor — no manual re-bootstrap step, unlike Hevy's `InvalidRefreshToken` case. This only becomes a hard failure (`GarminAuthRejected`) if that fallback also fails or no credentials were available to try.

`GARMIN_EMAIL`/`GARMIN_PASSWORD` are set in both local `.env` and as a Routine environment variable — unlike Hevy's password, this one's fine to keep live given the self-healing fallback above (see `plans/02-garmin-integration.md` for the reasoning Rob accepted this on).

**Error signals** (confirmed live): a wrong password raises `GarminConnectAuthenticationError` cleanly — `401 Unauthorized (Invalid Username or Password)` — no hang, no silent empty result.

**Data pull** (confirmed live against Rob's account): `get_activities_by_date(start, end)` for the last 7 days, `get_stats(date)` for resting HR (`restingHeartRate` field), `get_sleep_data(date)` for sleep score (`dailySleepDTO.sleepScores.overall.value`). VO2max is **not** reliably available from `get_max_metrics()` (returned empty on a real account with recent runs) — instead it's read off the most recent run activity's own `vO2MaxValue` field, which Garmin attaches directly to significant runs. `garmin_sync.py` only keeps `running`/`cycling`-family activity types in `sessions` (mapped to `"run"`/`"ride"`) — strength activities the watch also auto-records are dropped, since Hevy already owns those and double-logging them would inflate session counts.

**Transform** (implemented in `garmin_sync.py`, documented here for reference) — each qualifying activity → one `sessions` entry:
```json
{
  "date": "<activity.startTimeLocal, date part>",
  "type": "run",
  "source": "garmin",
  "garmin_id": 23815477028,
  "distance_km": 4.95,
  "time_min": 26.9,
  "avg_hr": 153.0
}
```
`garmin_id` is kept so re-pulling overlapping history can dedupe against what's already in `sessions`, same reasoning as `hevy_id`. Passive metrics → one `passive_metrics` entry per run (only fields actually returned are included, nothing fabricated):
```json
{"date": "2026-08-03", "resting_hr": 47, "sleep_score": 80, "vo2max": 48.0}
```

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
  "garmin_auth": "<tokenstore JSON string from garminconnect's client.dumps()>",
  "sessions": [
    {"date": "2026-08-02", "type": "strength", "source": "hevy", "hevy_id": "...", "exercises": [ ]},
    {"date": "2026-08-01", "type": "run", "source": "garmin", "garmin_id": 23815477028, "distance_km": 4.95, "time_min": 26.9, "avg_hr": 153.0},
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

Plain text, no markdown — the messenger channel renders it literally (same rule as `scheduler/CONTEXT.md`).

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

## Suggestion rules (for weekly-review's "This week's focus" line)

- Sessions <3 → flag consistency, ask what got in the way
- Soreness ≥7 twice after the same session type → flag the pattern
- A knee flag logged → remind about the VMO warm-up (`05-knee-care-and-warmup.md`) / suggest mentioning it to Simon if it persists
- A progress-marker retest due (4–8 week cadence per `03-progress-markers.md`) → prompt Rob to book it
- A failed Hevy pull (`AccessTokenExpired`/`InvalidRefreshToken` not resolved by refresh, or any other error) → say so plainly, don't report partial numbers as complete
- A failed Garmin pull (`GarminAuthRejected`, or any other error) → same rule, say so plainly
- VO2max or resting HR trending the wrong way two pulls running → flag sleep/recovery
