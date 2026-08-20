---
name: r-messenger
description: Poll robot's messenger channel for new messages from Rob and act on them, and send all outbound messages. Use when checking for instructions from Rob, processing inbound messages, or handling replies from Rob via robot's messenger channel.
---

# r-messenger

Single point of contact for all of robot's messenger I/O. Reads incoming messages from Rob and sends all outgoing messages from robot. This skill's name and interface are deliberately channel-agnostic — every other file in this repo refers to "r-messenger," never to a specific channel by name, so swapping the underlying channel in future only means rewriting this skill's internals (and its channel-conventions doc) rather than every file that sends or receives a message. The `r-` prefix avoids clashing with any generically-named "messenger" skill from elsewhere.

**Current channel: Telegram.** For setup, conventions, and send/receive mechanics of the channel actually in use today, read: `robot/telegram.md`. If the channel ever changes, that's a new conventions doc (e.g. `robot/signal.md`) and a rewrite of Steps 2, 3, and 5 below — the rest of this repo shouldn't need to change.

---

## Entry point

**Route A — Polling task (no prior context)**
You have been triggered by the polling scheduled task. Follow Steps 1–6 in order.

**Route B — Orchestrator hands you content to send**
The orchestrator has finished processing and is passing you content to send to Rob. One or more items may carry a trailing `[OPEN_QUESTION: ...]` / `[OPEN_QUESTION_RESOLVED: ...]` marker — strip and hold each the same way Step 4 describes. Skip to Step 5 with that content. Then do Step 6.

---

## Step 1 — Read state

Read `messenger-state.json` from Drive (see `robot/drive-state-io.md` for the read procedure):
```json
{
  "chat_id": "<Telegram chat id, or null if not yet bootstrapped>",
  "last_update_id": "<integer offset of the last processed update, or null>",
  "recent_messages": [
    {
      "message_id": "<Telegram message_id of the message robot sent>",
      "sent_at": "<ISO8601>",
      "domain": "<domain skill name, e.g. 'fitness', 'scheduler'>",
      "context": "<one-line summary of what was asked, or of the outcome once resolved>",
      "resolved_at": "<ISO8601, or null while still awaiting a reply>"
    }
  ]
}
```

If no file is found, treat `chat_id`/`last_update_id` as `null` and `recent_messages` as an empty list (first run). `recent_messages` holds every consequential/question-shaped message robot has sent recently, across every domain — not just one — pruned each write per Step 6, so it's never unbounded. (The `chat_id`/`last_update_id` shape is Telegram-shaped, since Telegram is the current channel — see `robot/telegram.md`. A future channel swap redefines that part the same way this one replaced WhatsApp's `last_polled_at`/`robot_sent_ids` shape. `recent_messages` is channel-level state — it exists here because resolving a reply needs the channel's own message ids — see `.claude/skills/r-orchestrator/SKILL.md` → Open question tracking for what it's for and how the orchestrator uses it; this file only owns reading, writing, and passing it through.)

---

## Step 2 — Fetch new updates

```bash
curl -s "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getUpdates?offset=<last_update_id + 1 if not null, else omit>&timeout=0"
```

Read `result` from the response — an array of updates, oldest first. See `robot/telegram.md` for why this returns the full backlog (no single-message limitation, unlike the previous WhatsApp channel).

If `result` is empty, skip to Step 6 (nothing to process).

---

## Step 3 — Authorize and determine messages from Rob

Telegram bot usernames aren't listed or browsable, but they aren't secret either — anyone who finds `@robotsteward_bot` (guessed, scanned for, leaked) could message it. This step is what stops a stranger's message from being bootstrapped as the owner or acted on as an instruction — see `robot/telegram.md` → Authorization for the full reasoning.

1. **If `chat_id` is `null` in state (not yet claimed):** scan every update in `result`, in order, for the first one whose `message.text` exactly matches `$TELEGRAM_CLAIM_PHRASE`.
   - **Found:** bootstrap `chat_id` from that update's `message.chat.id`. Discard every update up to and including the claim-phrase message itself — none of them are processed as instructions in Step 4, regardless of whose chat they're from, since ownership wasn't established yet when they arrived. Continue to step 2 below for any updates *after* the claim message in this same batch.
   - **Not found:** nothing to claim this run. Skip to Step 6 with `chat_id` still `null`. Still advance `last_update_id` to the highest `update_id` seen in `result` (so old noise isn't rescanned forever — a genuine claim-phrase message sent later always arrives as a fresh update regardless of what offset was last recorded, so this doesn't block a later claim).
2. **Once `chat_id` is known** (already stored, or just bootstrapped in step 1): of the updates not already discarded above, keep only those where `message.chat.id` matches `chat_id`. Treat each matching `message.text`, in order, as an instruction from Rob for Step 4 — alongside its `message.reply_to_message.message_id` if that field is present on the update (see `robot/telegram.md` → `reply_to_message`), so Step 4 can pass it through.
3. **Any update whose `chat.id` doesn't match `chat_id`** is discarded — not processed, not replied to. Note it as `[WARNING: messenger message ignored from unrecognized chat_id <id>]` for this run's log entry (`robot/logging.md`), so unexpected traffic still shows up in the weekly warning digest even though nothing was acted on.
4. Note the highest `update_id` across all updates in `result` (matched, unmatched, or discarded) — this becomes the new `last_update_id` in Step 6.

`getUpdates` never echoes robot's own `sendMessage` calls (confirmed — see `robot/telegram.md`), so there's no need to separately filter out robot's own sends the way the old WhatsApp channel had to.

---

## Step 4 — Call orchestrator

Invoke the `r-orchestrator` skill via the Skill tool, passing as input: Rob's message(s), in order, as separate messages if there were more than one (each with its `reply_to_message.message_id` from Step 3 if it had one), and the current `recent_messages` from Step 1 (or that it's empty).

The orchestrator will output reply text but will NOT send it. Take that output as the content to send in Step 5. One or more of the items in that output may carry a trailing `[OPEN_QUESTION: domain=<domain> | context=<summary>]` or `[OPEN_QUESTION_RESOLVED: message_id=<id> | context=<summary>]` marker (see `.claude/skills/r-orchestrator/SKILL.md` → Open question tracking) — strip each marker from the item it's attached to before sending (same treatment as a `[WARNING:]`/`[ERROR:]` marker, per `robot/logging.md`) and hold onto it for Step 6. More than one item in the same run can carry an `[OPEN_QUESTION: ...]` marker (e.g. several calendar invites in one invite-check run) — hold each separately.

---

## Step 5 — Send

Send each piece of content to Rob (see `robot/telegram.md` for send mechanics of the current channel). Send multiple messages separately, in sequence, to `chat_id`. For each item that carried a stripped `[OPEN_QUESTION: ...]` marker (Step 4), capture that send's `result.message_id` from the `sendMessage` response — Step 6 needs it.

---

## Step 6 — Update state

Write `messenger-state.json` to Drive (see `robot/drive-state-io.md` for the write procedure):
- `chat_id`: the bootstrapped or existing chat id
- `last_update_id`: the highest `update_id` seen this run (or unchanged if nothing new was fetched)
- `recent_messages`: start from the list read in Step 1, then apply, in order:
  1. For each `[OPEN_QUESTION: domain=<domain> | context=<summary>]` marker held from Step 4 → append a new entry: `{"message_id": <captured in Step 5>, "sent_at": <now>, "domain": <domain>, "context": <summary>, "resolved_at": null}`.
  2. For each `[OPEN_QUESTION_RESOLVED: message_id=<id> | context=<summary>]` marker held from Step 4 → find the entry with that `message_id` and update it in place: `context` to the new summary, `resolved_at` to now. No matching entry found (shouldn't normally happen) → skip, nothing to update.
  3. **Prune:** drop any entry older than 7 days (by `sent_at`); if more than 20 entries remain, drop the oldest first down to 20. Bounds the file's size — this is meant to give the orchestrator a working window of recent context, not a full history.

Each run is an independent session with no memory of prior runs — the only continuity is this file in Drive.
