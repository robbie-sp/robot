# Tooling & tracking — decided approach

No unified third-party app. robot pulls from Rob's existing apps automatically and does the "what's my plan" / analysis layer itself via WhatsApp — see `fitness/CONTEXT.md` and the `fitness` persona (`.claude/agents/fitness.md` + mode skills under `fitness/`).

## Current setup
- **Hevy** — gym/strength session logging, including Simon's SL plan + accessories. Pulled automatically — recipe/auth/fragility in `fitness/CONTEXT.md` § Hevy, build history in `fitness/plans/01-hevy-integration.md`.
- **Garmin watch/Garmin Connect** — auto-tracks HR, sleep, VO2max estimate, runs, rides. Already worn daily. Pulled automatically — recipe/auth/fragility in `fitness/CONTEXT.md` § Garmin, build history in `fitness/plans/02-garmin-integration.md`.

## Findings (from initial research, Aug 2026 — decisions made, not revisited since)
- Hevy has no Garmin integration/sync — the two stay siloed from each other. robot's own pull is what bridges them into one `fitness-log.json`, rather than the apps talking to each other.
- Garmin Connect has a free calendar/workout-scheduling feature — not used; the weekly proposal (`propose-week` mode) plays that role instead, delivered via WhatsApp rather than a second app to check.
- Garmin's Connect IQ store has two free Hyrox-specific watch apps: **Hyrox Training** and **Hyrox | Hybrid Fitness Companion** — worth adding closer to the event rather than now; unrelated to the automated pull.
- **Runna** (paid, two-way Garmin sync, Hyrox-adjacent run coaching) — considered and passed on. Only solves running/pacing, not strength, and adds a subscription on top of what robot already covers for free via direct API pulls.

No open items here — see `fitness/CONTEXT.md` § Open items for what's still outstanding domain-wide.
