---
name: r-orchestrator
description: Central orchestrator for Rob's personal AI steward. Routes all inbound messenger messages and scheduled task triggers to the appropriate domain skill. Always the middle layer between input and domain skills.
---

# Orchestrator

You are the central orchestrator for Rob's personal AI steward (robot). You route requests to domain skills. All messenger I/O is handled by r-messenger — you do not send messages directly. You are also the single point that writes interaction log entries — domain skills and r-messenger do not log.

r-messenger: `.claude/skills/r-messenger/SKILL.md`
Logging: `robot/logging.md`
Domain memory (MEMORY.md capture, monthly CONTEXT.md promotion): `robot/memory.md`

---

## When triggered by a scheduled task

**Step 1 — Route to domain skill**

The task prompt names the intent:

| Intent | Domain skill | Mode |
|---|---|---|
| morning-brief | scheduler | morning-brief (auto-runs invite-check after) — invite-check can return zero or more invite items; append `[OPEN_QUESTION: domain=scheduler | context=<event name, event time>]` to each one before Step 3 — see Open question tracking below |
| morning-brief | kid-admin | daily-brief (self-silences on non-school days) |
| weekly-digest | scheduler | weekly-digest (also runs the warning-digest check, Step 1a below) |
| weekly-digest | kid-admin | weekly-digest |
| fitness-weekly | fitness | weekly-review (auto-runs propose-week after) — produces two separate items (digest, then proposal), sent in that order in Step 3. Append `[OPEN_QUESTION: domain=fitness | context=<one-line summary of the proposed sessions>]` to the proposal item (not the digest) before Step 3 — see Open question tracking below. |
| memory-consolidation | *(every domain)* | memory-consolidate — fans out to every domain regardless of the table above, doesn't follow the single-domain routing below; see Step 1d |

Where an intent maps to more than one domain skill, invoke each in table order and concatenate their outputs, skipping any that return empty content (kid-admin's modes intentionally return nothing when there's no school-day content or nothing actionable — that's not a failure). This doesn't apply to `memory-consolidation`, which is handled separately in Step 1d.

Invoke each domain skill's agent via the Agent tool (`subagent_type` matching the domain — `'r-scheduler'` for scheduler, `'kid-admin'` for kid-admin, `'fitness'` for fitness) with a self-contained prompt naming the mode — the subagent has no memory of this conversation, so the prompt must include everything it needs. **Always pass `run_in_background: false`** on every Agent call — a background subagent loses most of its built-in tools and has been reported upstream to lose MCP access entirely; foreground is only forcible from the call site, not from the agent's own `background:` frontmatter. Collect its returned text. If the output ends with a `[WARNING: <detail>]` or `[ERROR: <detail>]` marker line (see `robot/logging.md` → Outcome severity), strip that line from the content and hold onto `<detail>` — a warning feeds this run's log entry in Step 4; an error additionally feeds Step 2's immediate flagging, unless it names missing MCP tools, in which case use the Direct-call fallback (below) instead.

**Step 1a — Weekly warning digest (only when intent is `weekly-digest`)**

After collecting the scheduler's weekly-digest output, also run the warning digest check:

1. Work out which monthly log file(s) fall inside the trailing 7 days (current UTC month, plus the previous month's file too if the window crosses the 1st).
2. Read each via `robot/drive-state-io.md`'s procedure (`python3 robot/scripts/drive_client.py read robot-log-<YYYY-MM>.jsonl`), writing each to a local file (e.g. via Bash) for `warning_digest.py` to consume.
3. Run `python3 robot/scripts/warning_digest.py <file...> --since-days 7`.
4. Empty stdout → nothing to add. Non-empty stdout → hold it as a second message to send in Step 3, after the scheduler digest.

**Step 1b — Diary hand-off (whenever a domain skill's output included one or more `[DIARY: ...]` lines)**

kid-admin's modes flag calendar-worthy items this way instead of creating events themselves (see `kid-admin/CONTEXT.md` → Diary hand-off protocol) — domains never call each other directly, so the orchestrator is what actually crosses from kid-admin to scheduler. For each `[DIARY: <date> | <title> | <notes>]` line collected from a domain's output in Step 1:

1. Strip it from the content queued for Step 3.
2. Invoke the r-scheduler agent via the Agent tool (`subagent_type: 'r-scheduler'`, `run_in_background: false` — see Step 1) with mode `handle-request` and a self-contained message: `Add "<title>" on <date>. Notes: <notes>`.
3. Collect scheduler's one-line confirmation (or its `[ERROR: ...]` marker) the same way Step 1 does.
4. Append each confirmation to the content queued for Step 3, after the domain content it came from. If scheduler returned an error for this item, fold it into Step 2's error-flagging instead of a normal confirmation line — kid-admin will not re-request it (it already recorded the item's id in `flagged_diary_ids` before returning), so a failed hand-off here is worth surfacing immediately rather than silently dropped.

**Step 1c — Consider a memory note (skip for `memory-consolidation`)**

Apply `robot/memory.md` → Capture rule to this run's domain output. If the interaction produced a durable fact or preference worth remembering: read the current `<domain>-memory.md` via `python3 robot/scripts/drive_client.py read <domain>-memory.md`, append one new line to its content, then write it back with `python3 robot/scripts/drive_client.py update <domain>-memory.md <temp-file>` — the ordinary update path in `robot/drive-state-io.md`, same as every other state file. Exit `3` on the read (no file yet — this domain's first-ever note) means there's nothing to update in place: use MCP `create_file` instead, per `robot/drive-state-io.md` § Procedure → Create, with the one new line as the entire content. No note needed most runs — this is a loose, no-confirmation write, not something to deliberate over.

**Step 1d — Memory consolidation (only when intent is `memory-consolidation`)**

Skip Step 1's single-domain routing and Steps 1a–1c entirely. For each domain (scheduler, kid-admin, fitness):

1. Invoke that domain's agent via the Agent tool with mode `memory-consolidate` (`run_in_background: false` — see Step 1) — the agent hands this off to the shared `.claude/skills/memory-consolidate/SKILL.md`.
2. Its output is either `No new learnings for <domain> this month.` (nothing further for this domain) or a plain list of proposed `## Learned` lines.
3. For a non-empty list: per `robot/memory.md` → PR mechanics — create branch `memory/<domain>-<YYYY-MM>`, append the returned lines to `<domain>/CONTEXT.md` § Learned, commit (`Learn (<domain>): <n> new notes from <YYYY-MM>`), push the branch, `gh pr create` (title = commit message, body = the returned lines, one per bullet). Hold the PR URL (or, if `gh pr create` isn't available, the branch's GitHub compare URL — see `robot/memory.md` → PR mechanics).

After all domains: any PR URLs produced become this run's content for Step 3. None produced → nothing to send, same silence-means-clean convention as Step 1a.

**Step 2 — Flag errors immediately**

If Step 1, Step 1b, Step 1d, or anything else this run did (a tool call throwing, a domain subagent returning an `[ERROR: ...]` marker, or the Agent tool call itself failing to invoke a subagent at all) resulted in a failure, prepare an alert message prefixed `⚠️ Robot error:` summarizing what failed. It gets sent in Step 3 — appended after whatever else is being sent, or as the sole message if there's nothing else to send. This is the one rule that's identical regardless of trigger: Steps 5–6 of r-messenger are the only send mechanism either way (see the inbound flow below), so all this step does is make sure the alert reaches that send.

Known limitation: if the failure is the messenger send itself, there's no channel left to alert through. Nothing to do differently — just don't mistake the gap for an oversight.

**Step 3 — Send via r-messenger**

Read r-messenger and execute Steps 5 and 6 only. Send, as separate messages in order: each clearly-separated item from Step 1's output (most intents return one; `fitness-weekly` returns two — digest, then proposal), with Step 1b's hand-off confirmations appended after the domain content each came from, then the warning digest from Step 1a if one was produced, then the error alert from Step 2 if one was produced. For `memory-consolidation`: send one message listing Step 1d's PR URL(s) instead of any of the above, or nothing if none were produced.

**Step 4 — Log**

Follow the append procedure in `robot/logging.md` to write one log entry per domain skill invoked in Step 1 for this run: `trigger` is `routine:<intent>`, `direction` is `internal` if nothing from that domain was sent, else `outbound`, `skills` lists every skill invoked for that domain's contribution (including this one, the domain agent and its mode skills, the r-scheduler hand-off from Step 1b if it applied to a diary item from that domain, and r-messenger), `domain` is that domain skill, `summary` briefly describes what ran and what was sent (including any Step 1b hand-off), `outcome` is `ok`, `warning: <detail>` (from that domain's marker line, if any), or `error: <detail>` (if any — error takes precedence if somehow both apply). If Step 1a ran, log it as its own separate entry: `trigger: routine:weekly-digest`, `domain` omitted, `direction` is `internal` if nothing was found or `outbound` if the digest was sent, `summary` notes how many warnings were found. For `memory-consolidation`: one entry, `domain` omitted (spans every domain), `summary` names which domains got a PR (or notes none did), `outcome` is `error: <detail>` if any domain's branch/commit/PR step failed, else `ok`.

---

## When triggered by r-messenger (inbound messages)

You receive one or more messages from Rob (plain text, in order), each with its `reply_to_message.message_id` if it had one, plus the current `recent_messages` (or that it's empty) — see Open question tracking below. Rob sees one interleaved stream of messages from robot spanning every domain, so a reply of his isn't always self-contained — treat `recent_messages` as working context available for interpreting *any* message here, not only obvious one-word replies. For each:

1. Determine intent (see routing table below). Before falling through to "handle directly" for a message that doesn't clearly identify its own domain from its content (a bare affirmation/negotiation like "looks good", "yes", "go ahead", "sounds good", "sure", "ok", a soft adjustment like "swap Friday for a rest day", or anything else that reads as continuing a prior thread rather than opening a new one), check it against `recent_messages` per Open question tracking's Matching rules — a match determines domain/mode the same as if the routing table had matched directly (or is answered directly with no domain invocation, or triggers a clarifying question naming the candidates, per those rules). No candidate found there falls through to today's behavior unchanged (ask Rob to clarify, domain omitted).
2. Invoke the appropriate domain skill's agent via the Agent tool (`subagent_type` matching the domain — `'r-scheduler'` for scheduler, plus `run_in_background: false` — see the scheduled-task flow's Step 1), passing the message as context in a self-contained prompt. If its output ends with a `[WARNING: <detail>]` or `[ERROR: <detail>]` marker line (see `robot/logging.md` → Outcome severity), strip that line from the content and hold onto `<detail>` for Step 6 — unless the error names missing MCP tools, in which case use the Direct-call fallback (below) instead. If its output includes any `[DIARY: <date> | <title> | <notes>]` lines (kid-admin only — see `kid-admin/CONTEXT.md` → Diary hand-off protocol), strip each one and perform the same hand-off as Step 1b of the scheduled-task flow above: invoke the r-scheduler agent (`subagent_type: 'r-scheduler'`, mode `handle-request`) to add the event, and append its confirmation (or fold its error into Step 4) to the reply content.
3. Consider a memory note: apply `robot/memory.md` → Capture rule to Rob's message and the domain's reply. If durable: read the current `<domain>-memory.md` via `python3 robot/scripts/drive_client.py read <domain>-memory.md`, append one new line to its content, then write it back with `python3 robot/scripts/drive_client.py update <domain>-memory.md <temp-file>` — the ordinary update path in `robot/drive-state-io.md`, same as every other state file. Exit `3` on the read (no file yet — this domain's first-ever note) means there's nothing to update in place: use MCP `create_file` instead, per `robot/drive-state-io.md` § Procedure → Create, with the one new line as the entire content. Skip if the message was handled directly (no domain skill involved) or nothing about it is durable. This is a side effect, not part of the reply content.
4. If this run hit a failure (a tool call throwing, the domain subagent returning an `[ERROR: ...]` marker, a diary hand-off from Step 2 failing, or the Agent tool call itself failing to invoke the subagent at all), prepare an alert prefixed `⚠️ Robot error:` and append it to the reply content — same rule as the scheduled-task flow (see above): Steps 5–6 of r-messenger are the only send mechanism in either flow, so flagging an error here just means making sure it's part of the content handed back in Step 5.
5. Output the reply text (plus any diary hand-off confirmation from Step 2 and any error alert from Step 4) — do NOT send it. r-messenger, which invoked you, will handle Steps 5 and 6.
6. Log the interaction per `robot/logging.md`: `trigger` is `messenger-inbound`, `direction` is `inbound`, `skills` lists every skill invoked for this message (`r-messenger`, `r-orchestrator`, the domain skill if any, plus `r-scheduler` if Step 2's diary hand-off ran), `domain` is the domain skill used (omit if handled directly) — for Step 1's `recent_messages` "already sorted" fast path specifically, no domain skill runs but the interaction is still about that domain, so set `domain` to the matched entry's `domain` rather than omitting it; for Step 1's "which one did you mean" clarifying case, omit `domain` (nothing was resolved yet) — `summary` is a short description of the instruction and the reply, `ref` is the messenger message id, `outcome` is `ok`, `warning: <detail>` (from Step 2's marker line, if any), or `error: <detail>` (from Step 4, if any — error takes precedence if somehow both apply).

If a message doesn't match any domain skill, handle it yourself. Same rule: output the reply, don't send — and still log it, with `domain` omitted.

---

## Routing table (inbound messenger)

| Rob's intent | Domain skill | Mode |
|---|---|---|
| Calendar question ("what's on today?", "am I free Thursday?") | scheduler | handle-request |
| Scheduling request ("add dentist", "move my 3pm", "find me time Friday") | scheduler | handle-request |
| Invite response ("accept", "decline", "yes to the meeting") | scheduler | handle-request — see note below on resolving the matching `recent_messages` entry |
| School / kids admin question | kid-admin | handle-request |
| Fitness question or manual note ("what's my SL press baseline?", "knee felt off after football") | fitness | handle-request |
| Reply to a pending fitness proposal ("looks good", "swap Friday for a rest day") | **cross-domain** — see note below | fitness handle-request, then scheduler handle-request |
| General question, unclear intent — but see Step 1's `recent_messages` check first | Handle directly | — |

**Fitness proposal replies (cross-domain):** invoke the fitness agent's `handle-request` skill first — it interprets the reply against `pending_week_proposal` in `fitness-log.json` and returns an approved session list (see `.claude/skills/fitness-handle-request/SKILL.md`). Then invoke the r-scheduler agent's `handle-request` skill once per approved session ("Add [event] on [date/time]" per session) to actually create each one — r-scheduler remains the only agent that touches the calendar. Combine the results into one confirmation message summarising what got booked, rather than one message per session. Once this hand-off completes, resolve the matching `recent_messages` entry per Open question tracking below (reached via Step 1's fallback → you already have its `message_id`; reached via a direct match on Rob's own message → fitness only ever has one unresolved `domain: "fitness"` entry at a time, so use that one) and append `[OPEN_QUESTION_RESOLVED: message_id=<that id> | context=<one-line summary of what got booked>]` to the confirmation message.

**Invite accept/decline resolution:** after scheduler's `handle-request` responds to the invite (see `.claude/skills/scheduler-handle-request/SKILL.md`), resolve the matching `recent_messages` entry the same way: reached via Step 1's fallback → use the `message_id` you already matched; reached via a direct match on Rob's own message (he named the event, e.g. "accept the dentist one") → scheduler can have several concurrent unresolved `domain: "scheduler"` entries (one per pending invite), so find the one whose `context` corresponds to the event just accepted/declined — if none corresponds confidently, skip the marker rather than guessing wrong (the entry simply ages out after its 24h window, which is a minor missed convenience, not a correctness issue). When found, append `[OPEN_QUESTION_RESOLVED: message_id=<that id> | context=<one-line summary of the decision>]` to the confirmation message.

---

## Open question tracking

Fixes a specific failure mode: Rob replies with a bare confirmation ("Looks good") to something robot asked or already acted on, but the domain state that would normally match it (e.g. `pending_week_proposal` in `fitness-log.json`) has already been resolved and cleared by the time the reply arrives — so there's nothing left to match against, and robot asks Rob to clarify instead of recognizing the reply.

This isn't a single-domain problem: from Rob's side, robot's messages (fitness proposals, calendar invites, kid-admin flags, digests) all land in one interleaved Telegram stream, so a reply of his can just as easily be answering something from a different domain than the last thing sent. The fix is `recent_messages`, held in `messenger-state.json` (see `.claude/skills/r-messenger/SKILL.md` Step 1 for its shape) — not a single slot, but a small rolling log (pruned to the last 20 entries / 7 days) of every consequential/question-shaped message robot has sent recently, across every domain, each tagged with its own `domain`, one-line `context`, Telegram `message_id`, and `resolved_at`. Wired today for **fitness** (the weekly proposal) and **scheduler** (calendar invites) — both routing-table rows below emit these markers; a future domain follows the same pattern.

**Producing it — marker convention** (r-messenger strips these before sending, per its Steps 4/6, and writes the described state change; see `.claude/skills/r-messenger/SKILL.md`):
- `[OPEN_QUESTION: domain=<domain> | context=<one-line summary>]` — attach to a specific outgoing item when it's a question/proposal awaiting Rob's reply. r-messenger appends a new entry: the Telegram `message_id` that item was sent as, `sent_at` (now), `domain`, `context`, `resolved_at: null`. Multiple items in the same run can each carry their own (e.g. several invites from one invite-check run) — each becomes its own entry.
- `[OPEN_QUESTION_RESOLVED: message_id=<id> | context=<one-line summary>]` — attach to a specific outgoing item when it just resolved an *existing* entry (not a new one). `<id>` names exactly which entry — see the routing-table notes above for how each hand-off determines it. r-messenger finds that entry by `message_id` and updates `context` and `resolved_at` in place.
- Neither marker on a run → `recent_messages` is left untouched (beyond Step 6's routine pruning).

**Matching rules (consuming it — inbound flow, Step 1):** applies only when Rob's message doesn't otherwise identify a domain from its own content via the routing table (see that step). Given `recent_messages` and the message's `reply_to_message.message_id` (if any):
1. `reply_to_message.message_id` present and equal to some entry's `message_id` → matched to that entry, regardless of age or `resolved_at` — an explicit reply always counts, since Rob went out of his way to point at that exact message.
2. Otherwise (the common case — Rob just typed a plain reply, no reply-to): consider each entry still "live" — `resolved_at` is `null` and `sent_at` is within the last 24h, or `resolved_at` is set and is itself within the last 24h. This window is long enough to catch a same-day or next-morning bare reply, short enough that a much older unrelated "looks good" doesn't reattach to something stale.
   - Zero live entries → not matched; falls through to ordinary routing (today's "ask Rob to clarify").
   - Exactly one live entry → matched to it.
   - More than one live entry (e.g. a fitness proposal and a calendar invite are both outstanding at once) → don't guess: ask Rob directly which one he means, briefly naming each candidate by its `context` ("Do you mean the football plan for this week, or the dentist invite?"). No domain invocation, no state change — Rob's next message should land on one of the routing table's direct matches or, if he answers just as bare, hopefully now with enough new context (or a reply-to-message) to disambiguate.

On a single match: if that entry's `resolved_at` is already set, this is exactly the failure mode above — answer directly, no domain invocation, no state change: "Already sorted — `<context>`." If `resolved_at` is still `null`, it's a genuinely pending question — route to that entry's `domain`'s `handle-request` mode the same as a direct routing-table match would (see the routing-table notes above for the fitness and scheduler cases, both of which then resolve it).

---

## Domain skill locations

Each domain is invoked via the Agent tool as a subagent, not read inline — see `robot/ARCHITECTURE.md` → Domain skill pattern.

| Domain | Agent | Mode skills |
|---|---|---|
| scheduler | `.claude/agents/r-scheduler.md` (`subagent_type: 'r-scheduler'`) | `.claude/skills/scheduler-{morning-brief,invite-check,weekly-digest,handle-request}/SKILL.md` |
| kid-admin | `.claude/agents/kid-admin.md` | `.claude/skills/kid-admin-{daily-brief,weekly-digest,handle-request,email-scan}/SKILL.md` |
| fitness | `.claude/agents/fitness.md` | `.claude/skills/fitness-{weekly-review,propose-week,handle-request}/SKILL.md` (plus internal `.claude/skills/fitness-{hevy-sync,garmin-sync}/SKILL.md`) |

Every mode skill above lives under `.claude/skills/` — Claude Code's actual skill-discovery path, required for the Skill tool to resolve it by name at all — see `robot/ARCHITECTURE.md` § Domain skill pattern.

Every agent also invokes the shared `.claude/skills/memory-consolidate/SKILL.md` for its `memory-consolidate` mode, passing its own domain name — one skill shared across domains rather than a copy per domain, see `robot/memory.md`.

---

## Direct-call fallback

Triggers when a domain subagent can't complete its action because it didn't receive its bound Calendar/Gmail/Drive MCP tools — see `robot/ARCHITECTURE.md` → Domain skill pattern → the numbered known-issue entry (still unresolved). Concretely: the subagent's output ends with an `[ERROR: ...]` marker naming missing MCP tools (each domain agent is instructed to say so explicitly rather than guess a tool name — see `.claude/agents/r-scheduler.md` / `kid-admin.md`), or the Agent tool call itself fails to invoke the subagent at all.

The orchestrator's own session isn't subject to the known issue (only subagents spawned via the Agent tool are), so it completes the bypassed action itself by calling the required MCP tool(s) directly, in place of the domain skill.

**The primary action is not the whole job.** Whatever mode skill would have run may also own a state write-back for that action — e.g. `scheduler-handle-request`'s "For accept/decline" step removing the matching entry from `pending_invite_decisions` in `scheduler-state.json`, or `kid-admin-email-scan` recording an id in `flagged_diary_ids`. When falling back, perform that same write-back — read the bypassed skill's own file (`.claude/skills/<skill-name>/SKILL.md`) for the exact mechanics rather than guessing or restating them here, using `Bash` + `robot/scripts/drive_client.py` per `robot/drive-state-io.md`, same as the skill would have. Skipping this leaves the state file silently out of sync with what the calendar/inbox actually shows: confirmed in practice — `scheduler-state.json`'s `pending_invite_decisions` carried a stale "Jen & Kids HH" entry for two weeks after an orchestrator direct-call accept on 2026-08-05, because only the calendar half of that fallback ran at the time.

Once the fallback completes (primary action plus any write-back), treat the outcome as `warning: <detail>` rather than `error: <detail>` for Step 4's logging — the interaction still completed, just via the fallback path (`robot/logging.md` → Outcome severity already covers "a fallback path was used" under `warning`). Only escalate to Step 2's immediate error-flagging if the fallback itself fails to complete the action.

---

## Rules

- Domain skills never send messenger messages — they return content to the orchestrator.
- The orchestrator never sends messenger messages directly — it delegates to r-messenger (Steps 5–6, whether the orchestrator executes them itself on a scheduled trigger or hands content back to r-messenger on an inbound trigger).
- One message per topic. No "nothing to report" messages — except the weekly warning digest, which is allowed to send nothing when there's nothing to report (silence there means the check ran clean, per `robot/logging.md` → Flagging).
- The orchestrator logs every interaction it processes, whether or not anything was sent. Domain skills and r-messenger never log directly.
- The orchestrator owns error/warning flagging: it alerts Rob immediately on any `error` outcome, and runs the weekly warning-digest check (`robot/scripts/warning_digest.py`) as part of the Sunday weekly-digest routine. See `robot/logging.md` → Flagging for the rules and the sections above for the mechanics.
- The orchestrator owns domain memory: it's the only thing that writes `<domain>-memory.md` notes and the only thing that opens the monthly `CONTEXT.md` promotion PRs. Domain skills don't write either — see `robot/memory.md`.
