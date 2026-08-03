# Plan 1 — Hevy integration

**Status:** functionally done — full auth+fetch loop (bootstrap → refresh → fetch) confirmed live end-to-end against Rob's real account (2026-08-02). One design item to hand to Plan 3: the refresh token rotates on every use, so it needs Drive-backed state, not a static Routine env var (see Steps 1-2 and `fitness/CONTEXT.md` § Hevy).
**Goal:** pull Hevy strength-session history (exercises, sets, reps, weights, dates) into the training log automatically, without a Hevy Pro subscription.

This file is self-contained — a fresh session can execute it without the conversation that produced it. Read the linked files below, not this summary alone.

## Read first

- [`robot/whatsapp.md`](../../robot/whatsapp.md) — the credential-handling pattern to copy (`WHAPI_TOKEN`: local gitignored `.env` + Routine environment variable; curl calls with a bearer/token header)
- [`fitness/03-progress-markers.md`](../03-progress-markers.md) — Simon's baseline SL press/curl lifts that need backfilling from Hevy history
- [`robot/ARCHITECTURE.md`](../../robot/ARCHITECTURE.md) → *Persistent state* section — the Drive create-new + read-latest write pattern `fitness-log.json` will use (that file's schema is defined in Plan 3, not here — this plan only needs to produce data in that shape)

## Findings (as researched, verify live — see Steps)

- No connector for Hevy exists in the MCP registry (checked and confirmed empty).
- Hevy's documented public API (`api.hevyapp.com`) requires a Pro subscription for an API key — not an option here (Rob doesn't want to require Pro).
- Without Pro, the same internal API the Hevy web/mobile clients use is reachable via `POST /login` with account email/password, returning access/refresh tokens. This is what the third-party `hevy-unofficial` PyPI package wraps.
- **Revised plan-altering finding:** `hevy-unofficial`'s own docs state web password login requires solving a **reCAPTCHA token**, and that "automated password login is difficult without browser automation" — its own recommended path is a one-time interactive browser login, not a scripted `POST /login`. A recurring cloud Routine re-running `POST /login` with a bare email/password on every trigger is therefore likely to get blocked or challenged, not just "drift" as originally assumed here.
  - **Design change:** don't store `HEVY_EMAIL`/`HEVY_PASSWORD` and re-login every run. Instead do a **one-time interactive login** (Rob, in his own browser — see Step 1) to obtain a long-lived `refresh_token`, store only that as the secret, and have the recurring automated pull do a plain-curl **token refresh** (no reCAPTCHA involved, since it isn't a fresh login) followed by the authenticated fetch. This also avoids ever putting Rob's actual account password in a Routine secret — a `refresh_token` is scoped/revocable in a way a password isn't.
  - **Unverified:** the exact refresh endpoint/request shape isn't documented anywhere found in research — Step 1 has Rob capture it by observation, since he'll have a real session to watch.
- Two different calling conventions were found in the wild (both reverse-engineered, treat as unverified until confirmed live):
  - **Web:** `Authorization: Bearer <access_token>`, `x-api-key: shelobs_hevy_web`, `hevy-platform: web`, `x-client-time: <unix-seconds>`. `access_token` reported to expire in ~15 min; refresh_token lifetime undocumented.
  - **Mobile-app-flavoured:** single `auth-token: <token>` header (no `Bearer` prefix), `x-api-key: klean_kanteen_insulated`, `User-Agent: okhttp/4.9.3`. Since Rob will be extracting tokens from his own browser session on hevy.com, the **web** convention is the one to use here.
  - Workout history endpoint: `GET https://api.hevyapp.com/feed_workouts_paged` — returns `{"workouts": [...]}`, each with `exercises[]` → `sets[]` (`weight_kg`, `reps`, `distance_meters`, `duration_seconds`). Exact pagination query params (page/pageSize/cursor) not found in research despite the "paged" name — confirm live.
  - `GET https://api.hevyapp.com/workout_count` → `{"workout_count": N}` — cheap way to sanity-check a pull covers full history.
- Because the recurring path (refresh + fetch) is plain REST once a `refresh_token` exists, it can still be done with `curl` as originally hoped, matching the Whapi pattern — Python is only needed (optionally) for the one-time bootstrap, not the recurring pull.
- This remains an **undocumented, reverse-engineered API** end to end — treat every request/response shape as unverified until confirmed live against Rob's real account.

## Steps

1. **One-time bootstrap (Rob, manual, in his own browser — chosen over scripted Playwright login): done 2026-08-02.**
   - Logged into `hevy.com`, captured the `auth2.0-token` cookie — confirmed shape: `{"access_token": ..., "refresh_token": ..., "expires_at": ...}` (URL-encoded JSON).
   - `HEVY_ACCESS_TOKEN` / `HEVY_REFRESH_TOKEN` are in the local gitignored `.env`. **Open item:** the values were pasted into chat rather than edited directly into the file (the thing Step 1 originally asked to avoid) — since they're already in this session's transcript, treat them as lower-trust going forward; consider rotating (re-doing this bootstrap to get a fresh token pair) once the integration is otherwise finished and no longer needs live debugging.
   - Not yet added as a Routine environment variable in `claude.ai/code` Environment settings — do that once Step 2's refresh gap is closed (no point wiring a Routine that can't refresh its own session).
2. **Spike — partially done, live against Rob's real 11-workout account (2026-08-02):**
   - ✅ **Fetch confirmed.** Web auth convention (`Authorization: Bearer`, `x-api-key: shelobs_hevy_web`, `hevy-platform: web`) works. The mobile convention (`auth-token:` header, `klean_kanteen_insulated` key) does **not** accept this token (`401 InvalidAuthToken`) — use web convention only.
   - ✅ **Full history pull confirmed**, via two endpoints combined — see `fitness/CONTEXT.md` § Hevy for the exact recipe and dedup logic. No single endpoint returns full history; `feed_workouts_paged` (recent ~2, params had no effect) + `workouts_batch/0` (older ones, capped at 10 for this account, index param had no observable effect across 0/1/5/10/100/9999) together covered all 11 real workouts with one overlapping item.
   - ✅ **Refresh confirmed.** The missing piece was `Authorization: Bearer <access_token>` alongside `refresh_token` in the body — the endpoint needs both, not just the refresh token. Real request/response shape captured live from Rob's browser and re-tested successfully via curl — see `fitness/CONTEXT.md` § Hevy. **The refresh token rotates on every call** (using a stale one returns `401 InvalidRefreshToken`), which means the recurring pull must write the new pair back to Drive-backed state after every run, not just read a static Routine env var — flagged for Plan 3.
3. **Document the recipe:** done for the fetch side — see [`fitness/CONTEXT.md`](../CONTEXT.md) § Hevy. Refresh section there is stubbed with the failed attempts, pending Step 2.
4. **Define the transform: done.** Hevy workout JSON → `fitness-log.json` session entries: `{"date": ..., "type": "strength", "source": "hevy", "exercises": [{"title": ..., "sets": [{"weight_kg": ..., "reps": ...}]}]}`, dropping Hevy's social/media fields (`like_count`, `comments`, `image_urls`, etc). Exact `fitness-log.json` schema lives in Plan 3 — coordinate with whichever plan runs first.
5. **Backfill: done.** Full history (11 sessions since Nov 2025) pulled and checked against `fitness/03-progress-markers.md`'s baseline — see that file's updated Baseline source note. SL press progression is clearly visible (40→62.5kg working weight); SL curl right/left split **cannot** be auto-derived from Hevy's set data (no side/leg field) — flagged there as needing Rob's manual recall instead.

## Verification

- ✅ A real pull against Rob's account returns recognisable recent workouts — confirmed (first exercise pulled was literally "Single Leg Press (Machine)").
- ✅ At least one historical session in the pulled data contains SL press numbers consistent with `fitness/03-progress-markers.md`'s baseline (working weight in the same 40-75kg range, clear upward trend) — full right/left curl match not possible, see Step 5 note.
- ✅ Expired-token failure signal confirmed live: `401` with `{"error": "AccessTokenExpired"}` — clean and catchable, no hang or silent empty result.
- ✅ Stale/rotated refresh-token failure signal confirmed live: `401` with `{"error": "InvalidRefreshToken"}` — same clean/catchable bar. This is also the signal for "Hevy needs re-bootstrapping" (e.g. if Rob revokes access, or the state file holding the rotating pair is lost) — `weekly-review` should treat it as a hard stop requiring Rob's attention, not something to silently retry.
- ✅ reCAPTCHA never came into play for the recurring refresh+fetch path, as expected — it's only a concern for a fresh password login, which this design avoids entirely after the one-time bootstrap.
- **Remaining before Plan 1 is fully closed out:** nothing code-wise, but the Drive-state design for the rotating refresh token (noted above) needs to actually be built — that's Plan 3 scope (the `fitness-log.json` / auth-state file plumbing), not this plan's.
