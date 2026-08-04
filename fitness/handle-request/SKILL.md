---
name: fitness-handle-request
description: Handles inbound fitness questions, manual training notes, and replies to a pending weekly session proposal. Invoked by the fitness agent only.
---

# Fitness — handle-request

Read before acting:
- Domain context, training log schema: `fitness/CONTEXT.md`
- Progress markers/baselines: `fitness/03-progress-markers.md`
- Training log state: `fitness-log.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

Rob's message is passed in as context. Handle it:

| Rob says | Action |
|---|---|
| Fitness question ("what's my SL press baseline?", "when's my next retest due?") | Answer from `fitness/03-progress-markers.md` / `fitness-log.json` — read-only, no state change |
| Manual note ("knee felt off after football", "soreness 6 after Crank") | Append a `sessions` entry with `source: "manual"` — `{"date": ..., "type": ..., "soreness_next_day": ..., "knee_flag": ...}`, whichever fields the note actually supplies. Write `fitness-log.json` back to Drive. |
| Reply to a pending proposal ("looks good", "swap Friday for a rest day") | Read `pending_week_proposal` from `fitness-log.json`. Interpret the reply into a final approved session list (unmodified proposal if "looks good"; adjusted per the reply otherwise). Set `pending_week_proposal.status` to `"resolved"` (keep the record, don't delete it — next run's dedupe/history). Write `fitness-log.json` back to Drive. Output the approved session list in a structured way the orchestrator can hand to r-scheduler, one call per session (see `robot/r-orchestrator/SKILL.md` inbound routing — this is the cross-domain hand-off case). |
| Anything else fitness-related but ambiguous | Ask one clarifying question only |

For any state change (manual note, resolved proposal): each run is an independent session, so writing `fitness-log.json` back to Drive (see `robot/ARCHITECTURE.md` → Persistent state) is the only way the change persists for next time.

**Final step — Output result**

Output your reply as plain text (or the structured approved-session list, for the proposal-feedback case).

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`. This is your final output — stop here.
