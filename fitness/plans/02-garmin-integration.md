# Plan 2 — Garmin integration

**Status:** not started
**Goal:** pull Garmin passive metrics (VO2max, resting HR, sleep score) and activity summaries (runs/rides) into the training log automatically.

This file is self-contained — a fresh session can execute it without the conversation that produced it. Read the linked files below, not this summary alone.

## Read first

- [`robot/whatsapp.md`](../../robot/whatsapp.md) — the credential-handling pattern to copy (`WHAPI_TOKEN`: local gitignored `.env` + Routine environment variable)
- [`fitness/01-assessment.md`](../01-assessment.md) and [`fitness/03-progress-markers.md`](../03-progress-markers.md) — which Garmin metrics matter (VO2max, resting HR, sleep, 5k time) and why
- [`robot/ARCHITECTURE.md`](../../robot/ARCHITECTURE.md) → *Persistent state* section — the Drive create-new + read-latest write pattern `fitness-log.json` will use (schema defined in Plan 3, not here)

## Findings (as researched, verify live — see Steps)

- No connector for Garmin exists in the MCP registry (checked and confirmed empty). No public API for individual Garmin accounts — the official Garmin Connect Developer Program is partner-only.
- `python-garminconnect` (cyberjunky, on GitHub/PyPI) is the standard unofficial wrapper — logs in with account credentials, exposes activities, sleep, VO2max, resting HR, fitness age.
- **It broke in March 2026**: Garmin tightened Cloudflare/TLS bot-detection, and every community library (this one, `garth`, downstream Home Assistant integrations) returned 401s overnight. The maintainers fixed `python-garminconnect` by rebuilding auth on `curl_cffi` (TLS impersonation of the Android app) — it's reported working again as of now, but this is a **real, accepted fragility**: a reverse-engineered integration that can break again without notice, from Garmin's side, at any time.
- Unlike Hevy (Plan 1), this needs **Python**, not plain `curl` — `curl_cffi`'s TLS impersonation can't be replicated in bash.

## Steps

1. **Credentials:** add `GARMIN_EMAIL` / `GARMIN_PASSWORD` — local gitignored `.env` + Routine environment variable, same pattern as Plan 1's Hevy credentials and `WHAPI_TOKEN`. Same real-password caveat as Plan 1 — flag to Rob before committing it as a Routine secret.
2. **Spike:** `pip install garminconnect` and confirm login + a pull of last-7-days activities, sleep, VO2max, and resting HR against Rob's real Garmin account. This is a community library with a recent breakage history — confirm current behaviour rather than trusting documentation/search results as still accurate.
3. **Document the recipe:** write the working `pip install garminconnect` + inline Python snippet (login via env vars, fetch the target metrics, print as JSON) into the Garmin section of `fitness/CONTEXT.md` (created in Plan 3 — if it doesn't exist yet, create a placeholder `## Garmin` section for Plan 3 to merge in). It should run via Bash inside a skill step, `pip install`-ing fresh each time since Routine runs are fresh containers — no persistent install to manage.
4. **Define the transform:** Garmin data → `fitness-log.json` entries — activity entries `{"date": ..., "type": "run"/"ride", "source": "garmin", "distance_km": ..., "time_min": ..., "avg_hr": ...}` and `passive_metrics` entries `{"date": ..., "vo2max": ..., "resting_hr": ..., "sleep_score": ...}`. Exact `fitness-log.json` schema lives in Plan 3 — coordinate with whichever plan runs first.
5. **Design for graceful failure:** if login or the pull fails, the caller (`weekly-review` mode, built in Plan 3) needs a clear failure signal it can report to Rob plainly ("couldn't reach Garmin this week") — not partial or stale data silently treated as current. Call this out explicitly in the documented recipe (e.g. non-zero exit / distinguishable error output) so Plan 3 wires it correctly.

## Verification

- A real pull against Rob's account returns current VO2max/resting-HR/sleep-score values and at least one recent run activity.
- A deliberately wrong password produces a clear, catchable failure rather than a hang or a silently empty result.
- Note in the plan/PR whether the March 2026 breakage pattern shows any sign of recurring (e.g. new 401s, CAPTCHA challenges) so Plan 3's failure-handling gets built with real symptoms in mind, not hypothetical ones.
