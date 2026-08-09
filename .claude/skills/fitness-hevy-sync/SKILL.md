---
name: fitness-hevy-sync
description: Pulls Rob's strength-training history from Hevy's unofficial API. Refreshes auth, fetches full workout history, transforms to fitness-log.json session shape. Invoked by the fitness agent only (normally chained from fitness-weekly-review).
---

# Fitness — hevy-sync

Single point of contact for Hevy I/O. Its job is turning the current `hevy_auth` token pair plus the set of already-known workout ids into a fresh token pair plus any genuinely new sessions. As of the direct Drive API migration (`robot/drive-state-io.md`), it fetches those inputs itself — a direct, non-MCP read of `fitness-log.json` via `robot/scripts/drive_client.py` — rather than being handed them by the caller. It still does not *write* `fitness-log.json`, and it does not analyse, format, or send anything: the caller (`fitness-weekly-review`) still owns the write, so there's exactly one writer for that file per run.

Background on the API itself (auth model, endpoint findings, error signals, why this needed reverse-engineering) lives in `fitness/CONTEXT.md` § Hevy and `fitness/plans/01-hevy-integration.md` — read those for the "why"; this file is only the "how to run it."

---

## Entry point

**Step 1 — Run the script**

```bash
python3 .claude/skills/fitness-hevy-sync/hevy_sync.py
```

No arguments, no env vars to set inline — the script self-fetches `hevy_auth` and the known `hevy_id` set from `fitness-log.json` via `robot/scripts/drive_client.py`, which reads `GOOGLE_SERVICE_ACCOUNT_JSON` from the environment (already present as a Routine/environment default — see `fitness/CONTEXT.md` § Data sources & auth, don't pass it inline).

**Step 2 — Handle the result**

The script prints one JSON object to stdout and exits 0 or 1:
- **Exit 0:** `{"hevy_auth": {...new access/refresh/expires_at...}, "new_sessions": [...]}`. Return this as-is to the caller.
- **Exit 1, `error: "InvalidRefreshToken"`:** the stored refresh token is dead — Hevy needs re-bootstrapping (`fitness/plans/01-hevy-integration.md` Step 1, a manual DevTools token capture from Rob). Return `{"error": "hevy_needs_rebootstrap", "detail": "InvalidRefreshToken"}` to the caller — this is a hard stop needing Rob's attention, not something to retry.
- **Exit 1, `error: "DriveFetchFailed"`:** `fitness-log.json` itself couldn't be read via the direct Drive API path — check `GOOGLE_SERVICE_ACCOUNT_JSON` is still set and the service account still has folder access (see `fitness/CONTEXT.md` § Data sources & auth). Also a hard stop needing Rob's attention, distinct from the Hevy-specific case above. Return `{"error": "hevy_drive_fetch_failed", "detail": "<the detail value>"}`.
- **Exit 1, any other `error`:** treat as a transient/unknown failure. Return `{"error": "hevy_pull_failed", "detail": "<the error value>"}`. If the error payload also includes `hevy_auth` (the refresh itself succeeded but a later fetch failed), pass that through too so the caller can still persist the refreshed tokens even though this run's data pull failed — no point burning a token rotation for nothing.

**Step 3 — Output result**

Output the structured result from Step 2, and nothing else — no `[WARNING:]`/`[ERROR:]` marker here, unlike some internal skills (see `robot/ARCHITECTURE.md` § Domain skill pattern): this one returns bare structured data, and `fitness-weekly-review` is what turns a failure here into that convention on its own final output. This is your final output — stop here.
