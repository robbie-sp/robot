---
name: fitness-hevy-sync
description: Pulls Rob's strength-training history from Hevy's unofficial API. Refreshes auth, fetches full workout history, transforms to fitness-log.json session shape. Invoked by the fitness persona only (normally chained from fitness-weekly-review).
---

# Fitness — hevy-sync

Single point of contact for Hevy I/O. Its only job is turning the current `hevy_auth` token pair plus a list of already-known workout ids into a fresh token pair plus any genuinely new sessions. It does not read or write `fitness-log.json` itself, and it does not analyse, format, or send anything — the caller (`fitness-weekly-review`) owns the Drive read/write, so there's exactly one writer for that file per run.

Background on the API itself (auth model, endpoint findings, error signals, why this needed reverse-engineering) lives in `fitness/CONTEXT.md` § Hevy and `fitness/plans/01-hevy-integration.md` — read those for the "why"; this file is only the "how to run it."

---

## Entry point

You are given: the current `hevy_auth` object from `fitness-log.json` (`access_token`, `refresh_token`) and the list of `hevy_id` values already present in `sessions`.

**Step 1 — Write the known-ids file**

Write the known `hevy_id` list to a temp JSON file (e.g. via Bash), as a plain JSON array: `["id1", "id2", ...]`.

**Step 2 — Run the script**

```bash
HEVY_ACCESS_TOKEN="<access_token>" HEVY_REFRESH_TOKEN="<refresh_token>" \
  python3 robot/scripts/hevy_sync.py <path-to-known-ids-file>
```

Set the two env vars inline on the command (not exported into the wider shell session) so they don't linger longer than this one call needs.

**Step 3 — Handle the result**

The script prints one JSON object to stdout and exits 0 or 1:
- **Exit 0:** `{"hevy_auth": {...new access/refresh/expires_at...}, "new_sessions": [...]}`. Return this as-is to the caller.
- **Exit 1, `error: "InvalidRefreshToken"`:** the stored refresh token is dead — Hevy needs re-bootstrapping (`fitness/plans/01-hevy-integration.md` Step 1, a manual DevTools token capture from Rob). Return `{"error": "hevy_needs_rebootstrap", "detail": "InvalidRefreshToken"}` to the caller — this is a hard stop needing Rob's attention, not something to retry.
- **Exit 1, any other `error`:** treat as a transient/unknown failure. Return `{"error": "hevy_pull_failed", "detail": "<the error value>"}`. If the error payload also includes `hevy_auth` (the refresh itself succeeded but a later fetch failed), pass that through too so the caller can still persist the refreshed tokens even though this run's data pull failed — no point burning a token rotation for nothing.

**Step 4 — Output result**

Output the structured result from Step 3, and nothing else — no `[WARNING:]`/`[ERROR:]` marker line here (that convention is for a domain skill's final free-text reply to the orchestrator, per `robot/logging.md`; this skill returns structured data to its caller, `fitness-weekly-review`, which is what turns a failure here into that convention on its own final output). This is your final output — stop here.
