# Tooling & tracking — decided approach

No unified third-party app. robot pulls from Rob's existing apps automatically and does the "what's my plan" / analysis layer itself via WhatsApp — see `fitness/CONTEXT.md` and the `fitness` persona (`.claude/agents/fitness.md` + mode skills under `fitness/`).

## Current setup
- **Hevy** — gym/strength session logging, including Simon's SL plan + accessories. **Pulled automatically** by `fitness-weekly-review` via Hevy's unofficial API — built and confirmed live 2026-08-02/03, see `fitness/plans/01-hevy-integration.md`.
- **Garmin watch/Garmin Connect** — auto-tracks HR, sleep, VO2max estimate, runs, rides. Already worn daily. **Not yet pulled automatically** — `fitness/plans/02-garmin-integration.md` designed but not executed; `weekly-review` skips conditioning metrics and Garmin-sourced activities until it lands.

## Findings (from initial research, Aug 2026)
- Hevy has no Garmin integration/sync — the two stay siloed from each other. robot's own pull (Hevy now, Garmin once Plan 2 lands) is what bridges them into one `fitness-log.json`, rather than the apps talking to each other.
- Garmin Connect has a free calendar/workout-scheduling feature — not used; the weekly proposal (`propose-week` mode) plays that role instead, delivered via WhatsApp rather than a second app to check.
- Garmin's Connect IQ store has two free Hyrox-specific watch apps: **Hyrox Training** and **Hyrox | Hybrid Fitness Companion** — worth adding closer to the event rather than now; unrelated to the automated pull.
- **Runna** (paid, two-way Garmin sync, Hyrox-adjacent run coaching) — considered and passed on. Only solves running/pacing, not strength, and adds a subscription on top of what robot already covers for free via direct API pulls.

## Next step
Execute `fitness/plans/02-garmin-integration.md` to close the remaining gap (conditioning metrics, run/ride activity logging).
