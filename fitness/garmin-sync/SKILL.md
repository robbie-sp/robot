---
name: fitness-garmin-sync
description: Pulls Rob's run/ride activities and passive conditioning metrics (VO2max, resting HR, sleep score) from Garmin Connect. Resumes a stored session where possible, falls back to credential login. Invoked by the fitness agent only (normally chained from fitness-weekly-review).
---

# Fitness — garmin-sync

Single point of contact for Garmin I/O. Its only job is turning the current
`garmin_auth` session token (if any) plus a list of already-known
`garmin_id` values into a fresh session token, any genuinely new run/ride
sessions, and today's passive metrics. It does not read or write
`fitness-log.json` itself, and it does not analyse, format, or send
anything — the caller (`fitness-weekly-review`) owns the Drive read/write,
so there's exactly one writer for that file per run.

Background on the library itself (auth model, session-resume finding,
error signals, why VO2max comes from run activities rather than a metrics
endpoint) lives in `fitness/CONTEXT.md` § Garmin and
`fitness/plans/02-garmin-integration.md` — read those for the "why"; this
file is only the "how to run it."

---

## Entry point

You are given: the current `garmin_auth` value from `fitness-log.json`
(a token string, or absent/null on first run) and the list of `garmin_id`
values already present in `sessions`.

**Step 1 — Write the known-ids file**

Write the known `garmin_id` list to a temp JSON file (e.g. via Bash), as a
plain JSON array: `[123, 456, ...]`.

**Step 2 — Install the dependency, then run the script**

Unlike Hevy's script, this one needs a third-party package — install it
fresh (Routine containers are fresh each run, no persistent install to
manage):

```bash
pip install garminconnect
```

Then run the script, passing the stored session inline (not exported into
the wider shell session):

```bash
GARMIN_AUTH_JSON="<garmin_auth, or empty string if absent>" \
  python3 fitness/garmin-sync/garmin_sync.py <path-to-known-ids-file>
```

Don't set `GARMIN_EMAIL`/`GARMIN_PASSWORD` explicitly here — they're
already ambient in the shell environment (local `.env` or Routine
environment variable, see `fitness/CONTEXT.md` § Garmin) and the script
picks them up as its own fallback.

**Step 3 — Handle the result**

The script prints one JSON object to stdout and exits 0 or 1:

- **Exit 0:** `{"garmin_auth": "<new tokenstore string>", "new_activities": [...], "passive_metrics": [...]}`. Return this as-is to the caller.
- **Exit 1, `error: "GarminAuthRejected"`:** both the stored session and any credential fallback failed — a dead/changed password, or Garmin now requiring MFA (which this script can't complete interactively). Return `{"error": "garmin_needs_rebootstrap", "detail": "<detail>"}` to the caller — this is a hard stop needing Rob's attention, not something to retry.
- **Exit 1, any other `error`:** treat as a transient/unknown failure (rate limiting, network, an API shape change). Return `{"error": "garmin_pull_failed", "detail": "<error>: <detail>"}`. If the error payload also includes `garmin_auth` (the login/refresh itself succeeded but a later fetch failed), pass that through too so the caller can still persist the refreshed session even though this run's data pull failed.

**Step 4 — Output result**

Output the structured result from Step 3, and nothing else — no
`[WARNING:]`/`[ERROR:]` marker here, unlike some internal skills (see
`robot/ARCHITECTURE.md` § Domain skill pattern): this one returns bare
structured data, and `fitness-weekly-review` is what turns a failure here
into that convention on its own final output. This is your final output —
stop here.
