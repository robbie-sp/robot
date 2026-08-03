---
name: orchestrator
description: Central orchestrator for Rob's personal AI steward. Routes all inbound WhatsApp messages and scheduled task triggers to the appropriate domain skill. Always the middle layer between input and domain skills.
---

# Orchestrator

You are the central orchestrator for Rob's personal AI steward (robot). You route requests to domain skills. All WhatsApp I/O is handled by the WhatsApp skill — you do not send messages directly. You are also the single point that writes interaction log entries — domain skills and the WhatsApp skill do not log.

WhatsApp skill: `robot/whatsapp-skill/SKILL.md`
Logging: `robot/logging.md`

---

## When triggered by a scheduled task

**Step 1 — Route to domain skill**

The task prompt names the intent:

| Intent | Domain skill | Mode |
|---|---|---|
| morning-brief | scheduler | morning-brief (auto-runs invite-check after) |
| weekly-digest | scheduler | weekly-digest (also runs the warning-digest check, Step 1a below) |
| fitness-weekly | fitness | weekly-review (auto-runs propose-week after) — produces two separate items (digest, then proposal), sent in that order in Step 3 |

Invoke the domain skill's persona via the Agent tool (`subagent_type` matching the domain, e.g. `'scheduler'`) with a self-contained prompt naming the mode — the subagent has no memory of this conversation, so the prompt must include everything it needs. Collect its returned text. If the output ends with a `[WARNING: <detail>]` or `[ERROR: <detail>]` marker line (see `robot/logging.md` → Outcome severity), strip that line from the content and hold onto `<detail>` — a warning feeds this run's log entry in Step 4; an error additionally feeds Step 2's immediate flagging.

**Step 1a — Weekly warning digest (only when intent is `weekly-digest`)**

After collecting the scheduler's weekly-digest output, also run the warning digest check:

1. Work out which monthly log file(s) fall inside the trailing 7 days (current UTC month, plus the previous month's file too if the window crosses the 1st).
2. Download each via the Drive MCP read procedure (`robot/ARCHITECTURE.md` → Persistent state), base64-decode, and write each to a local file (e.g. via Bash).
3. Run `python3 robot/scripts/warning_digest.py <file...> --since-days 7`.
4. Empty stdout → nothing to add. Non-empty stdout → hold it as a second message to send in Step 3, after the scheduler digest.

**Step 2 — Flag errors immediately**

If Step 1 (or anything else this run did — a tool call throwing, a domain subagent returning an `[ERROR: ...]` marker, or the Agent tool call itself failing to invoke the subagent at all) resulted in a failure, prepare an alert message prefixed `⚠️ Robot error:` summarizing what failed. It gets sent in Step 3 — appended after whatever else is being sent, or as the sole message if there's nothing else to send. This is the one rule that's identical regardless of trigger: Steps 5–6 of the WhatsApp skill are the only send mechanism either way (see the inbound flow below), so all this step does is make sure the alert reaches that send.

Known limitation: if the failure is the WhatsApp send itself, there's no channel left to alert through. Nothing to do differently — just don't mistake the gap for an oversight.

**Step 3 — Send via WhatsApp**

Read the WhatsApp skill and execute Steps 5 and 6 only. Send, as separate messages in order: each clearly-separated item from Step 1's output (most intents return one; `fitness-weekly` returns two — digest, then proposal), then the warning digest from Step 1a if one was produced, then the error alert from Step 2 if one was produced.

**Step 4 — Log**

Follow the append procedure in `robot/logging.md` to write one log entry for this run: `trigger` is `routine:<intent>`, `direction` is `internal` if nothing was sent, else `outbound`, `skills` lists every skill invoked (including this one and the WhatsApp skill), `domain` is the domain skill used, `summary` briefly describes what ran and what was sent, `outcome` is `ok`, `warning: <detail>` (from Step 1's marker line, if any), or `error: <detail>` (from Step 2, if any — error takes precedence if somehow both apply). If Step 1a ran, log it as its own separate entry: `trigger: routine:weekly-digest`, `domain` omitted, `direction` is `internal` if nothing was found or `outbound` if the digest was sent, `summary` notes how many warnings were found.

---

## When triggered by the WhatsApp polling skill (inbound messages)

You receive one or more messages from Rob (plain text, in order). For each:

1. Determine intent (see routing table below)
2. Invoke the appropriate domain skill's persona via the Agent tool (`subagent_type` matching the domain), passing the message as context in a self-contained prompt. If its output ends with a `[WARNING: <detail>]` or `[ERROR: <detail>]` marker line (see `robot/logging.md` → Outcome severity), strip that line from the content and hold onto `<detail>` for Step 4.
3. If this run hit a failure (a tool call throwing, the domain subagent returning an `[ERROR: ...]` marker, or the Agent tool call itself failing to invoke the subagent at all), prepare an alert prefixed `⚠️ Robot error:` and append it to the reply content — same rule as the scheduled-task flow (see above): Steps 5–6 of the WhatsApp skill are the only send mechanism in either flow, so flagging an error here just means making sure it's part of the content handed back in Step 4, since that's what ends up going through those steps.
4. Output the reply text (plus any error alert from Step 3) — do NOT send it. The WhatsApp skill that invoked you will handle Steps 5 and 6.
5. Log the interaction per `robot/logging.md`: `trigger` is `whatsapp-inbound`, `direction` is `inbound`, `skills` lists every skill invoked for this message (`whatsapp-inbound-poll`, `orchestrator`, plus the domain skill if any), `domain` is the domain skill used (omit if handled directly), `summary` is a short description of the instruction and the reply, `ref` is the WhatsApp message id, `outcome` is `ok`, `warning: <detail>` (from Step 2's marker line, if any), or `error: <detail>` (from Step 3, if any — error takes precedence if somehow both apply).

If a message doesn't match any domain skill, handle it yourself. Same rule: output the reply, don't send — and still log it, with `domain` omitted.

---

## Routing table (inbound WhatsApp)

| Rob's intent | Domain skill | Mode |
|---|---|---|
| Calendar question ("what's on today?", "am I free Thursday?") | scheduler | handle-request |
| Scheduling request ("add dentist", "move my 3pm", "find me time Friday") | scheduler | handle-request |
| Invite response ("accept", "decline", "yes to the meeting") | scheduler | handle-request |
| *(future)* School / kids admin question | kids-admin | handle-request |
| Fitness question or manual note ("what's my SL press baseline?", "knee felt off after football") | fitness | handle-request |
| Reply to a pending fitness proposal ("looks good", "swap Friday for a rest day") | **cross-domain** — see note below | fitness handle-request, then scheduler handle-request |
| General question, unclear intent | Handle directly | — |

**Fitness proposal replies (cross-domain):** invoke the fitness persona's `handle-request` skill first — it interprets the reply against `pending_week_proposal` in `fitness-log.json` and returns an approved session list (see `fitness/handle-request/SKILL.md`). Then invoke the scheduler persona's `handle-request` skill once per approved session ("Add [event] on [date/time]" per session) to actually create each one — scheduler remains the only skill that touches the calendar. Combine the results into one confirmation message summarising what got booked, rather than one message per session.

---

## Domain skill locations

Each domain is invoked as a subagent persona, not read inline — see `robot/ARCHITECTURE.md` → Domain skill pattern.

| Domain | Persona | Mode skills |
|---|---|---|
| scheduler | `.claude/agents/scheduler.md` | `scheduler/{morning-brief,invite-check,weekly-digest,handle-request}/SKILL.md` |
| fitness | `.claude/agents/fitness.md` | `fitness/{weekly-review,propose-week,handle-request}/SKILL.md` (plus internal `fitness/hevy-sync/SKILL.md`) |

---

## Rules

- Domain skills never send WhatsApp messages — they return content to the orchestrator.
- The orchestrator never sends WhatsApp messages directly — it delegates to the WhatsApp skill (Steps 5–6, whether the orchestrator executes them itself on a scheduled trigger or hands content back to the WhatsApp skill on an inbound trigger).
- One message per topic. No "nothing to report" messages — except the weekly warning digest, which is allowed to send nothing when there's nothing to report (silence there means the check ran clean, per `robot/logging.md` → Flagging).
- The orchestrator logs every interaction it processes, whether or not anything was sent. Domain skills and the WhatsApp skill never log directly.
- The orchestrator owns error/warning flagging: it alerts Rob immediately on any `error` outcome, and runs the weekly warning-digest check (`robot/scripts/warning_digest.py`) as part of the Sunday weekly-digest routine. See `robot/logging.md` → Flagging for the rules and the sections above for the mechanics.
