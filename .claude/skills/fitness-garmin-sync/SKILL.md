---
name: fitness-garmin-sync
description: Pulls Rob's run/ride activities and passive conditioning metrics (VO2max, resting HR, sleep score) from Garmin Connect. Resumes a stored session where possible, falls back to credential login. Invoked by the fitness agent only (normally chained from fitness-weekly-review).
---

# Fitness — garmin-sync

Single point of contact for Garmin I/O. Its job is turning the current
`garmin_auth` session token (if any) plus the set of already-known
`garmin_id` values into a fresh session token, any genuinely new run/ride
sessions, and today's passive metrics. As of the direct Drive API
migration (`robot/drive-state-io.md`), it fetches those inputs itself — a
direct, non-MCP read of `fitness-log.json` via `robot/scripts/drive_client.py`
— rather than being handed them by the caller, mirroring
`.claude/skills/fitness-hevy-sync/hevy_sync.py`. It still does not *write*
`fitness-log.json`, and it does not analyse, format, or send anything —
the caller (`fitness-weekly-review`) still owns the write, so there's
exactly one writer for that file per run.

Background on the library itself (auth model, session-resume finding,
error signals, why VO2max comes from run activities rather than a metrics
endpoint) lives in `fitness/CONTEXT.md` § Garmin and
`fitness/plans/02-garmin-integration.md` — read those for the "why"; this
file is only the "how to run it."

---

## Entry point

**Step 1 — Install the dependency, then run the script**

Unlike Hevy's script, this one needs a third-party package — install it
fresh (Routine containers are fresh each run, no persistent install to
manage):

```bash
pip install garminconnect
```

Then run the script — no arguments, no env vars to set inline:

```bash
python3 .claude/skills/fitness-garmin-sync/garmin_sync.py
```

The script self-fetches `garmin_auth` and the known `garmin_id` set from
`fitness-log.json` via `drive_client.py`, which reads
`GOOGLE_SERVICE_ACCOUNT_JSON` from the environment (already present as a
Routine/environment default — see `fitness/CONTEXT.md` § Data sources &
auth, don't pass it inline). `GARMIN_EMAIL`/`GARMIN_PASSWORD` are also
already ambient in the shell environment (local `.env` or Routine
environment variable, see `fitness/CONTEXT.md` § Garmin) and the script
picks them up as its own fallback if `fitness-log.json` has no
`garmin_auth` yet, or if the stored session is rejected.

**Step 2 — Handle the result**

The script prints one JSON object to stdout and exits 0 or 1:

- **Exit 0:** `{"garmin_auth": "<new tokenstore string>", "new_activities": [...], "passive_metrics": [...]}`. Return this as-is to the caller.
- **Exit 1, `error: "DriveFetchFailed"`:** `fitness-log.json` itself couldn't be read via the direct Drive API path — check `GOOGLE_SERVICE_ACCOUNT_JSON` is still set and the service account still has folder access (see `fitness/CONTEXT.md` § Data sources & auth). A hard stop needing Rob's attention. Return `{"error": "garmin_drive_fetch_failed", "detail": "<the detail value>"}`.
- **Exit 1, `error: "GarminAuthRejected"`:** both the stored session and any credential fallback failed — a dead/changed password, or Garmin now requiring MFA (which this script can't complete interactively). Return `{"error": "garmin_needs_rebootstrap", "detail": "<detail>"}` to the caller — this is a hard stop needing Rob's attention, not something to retry.
- **Exit 1, any other `error`:** treat as a transient/unknown failure (rate limiting, network, an API shape change). Return `{"error": "garmin_pull_failed", "detail": "<error>: <detail>"}`. If the error payload also includes `garmin_auth` (the login/refresh itself succeeded but a later fetch failed), pass that through too so the caller can still persist the refreshed session even though this run's data pull failed.

**Step 3 — Output result**

Output the structured result from Step 2, and nothing else — no
`[WARNING:]`/`[ERROR:]` marker here, unlike some internal skills (see
`robot/ARCHITECTURE.md` § Domain skill pattern): this one returns bare
structured data, and `fitness-weekly-review` is what turns a failure here
into that convention on its own final output. This is your final output —
stop here.
