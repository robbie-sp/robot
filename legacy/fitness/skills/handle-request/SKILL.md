---
name: fitness-handle-request
description: Handles inbound fitness questions, manual training notes, and replies to a pending weekly session proposal.
---

# Fitness — handle-request

Read before acting: [CONTEXT.md](../../CONTEXT.md), [progress markers](../../03-progress-markers.md) and the training log, `fitness-log.json`.

| The owner says | Action |
|---|---|
| Fitness question ("what's my SL press baseline?", "when's my next retest due?") | Answer from the progress markers and the log; no state change |
| Manual note ("knee felt off after football", "soreness 6 after Crank") | Append a `sessions` entry with `source: "manual"` and whichever of `date`, `type`, `soreness_next_day`, `knee_flag` the note supplies; write the log |
| Reply to a pending proposal ("looks good", "swap Friday for a rest day") | If `pending_week_proposal.status` is not `awaiting_feedback`, say there is no proposal awaiting a reply. Otherwise apply the reply, set the status to `resolved` (keep the record), write the log, and book each approved session in the calendar |
| Anything else ambiguous | Ask one clarifying question |
