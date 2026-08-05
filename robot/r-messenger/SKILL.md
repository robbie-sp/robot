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
The orchestrator has finished processing and is passing you content to send to Rob. Skip to Step 5 with that content. Then do Step 6.

---

## Step 1 — Read state

Read `messenger-state.json` from Drive (see `robot/ARCHITECTURE.md` → Persistent state for the read procedure):
```json
{
  "chat_id": "<Telegram chat id, or null if not yet bootstrapped>",
  "last_update_id": "<integer offset of the last processed update, or null>"
}
```

If no file is found, treat both fields as `null` (first run). (This schema is Telegram-shaped, since Telegram is the current channel — see `robot/telegram.md`. A future channel swap redefines this schema the same way this one replaced WhatsApp's `last_polled_at`/`robot_sent_ids` shape.)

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
2. **Once `chat_id` is known** (already stored, or just bootstrapped in step 1): of the updates not already discarded above, keep only those where `message.chat.id` matches `chat_id`. Treat each matching `message.text`, in order, as an instruction from Rob for Step 4.
3. **Any update whose `chat.id` doesn't match `chat_id`** is discarded — not processed, not replied to. Note it as `[WARNING: messenger message ignored from unrecognized chat_id <id>]` for this run's log entry (`robot/logging.md`), so unexpected traffic still shows up in the weekly warning digest even though nothing was acted on.
4. Note the highest `update_id` across all updates in `result` (matched, unmatched, or discarded) — this becomes the new `last_update_id` in Step 6.

`getUpdates` never echoes robot's own `sendMessage` calls (confirmed — see `robot/telegram.md`), so there's no need to separately filter out robot's own sends the way the old WhatsApp channel had to.

---

## Step 4 — Call orchestrator

Using the **Read tool** on the literal path `robot/r-orchestrator/SKILL.md`, read and follow its instructions, passing Rob's message(s) as input, in order, as separate messages if there were more than one. Do **not** reach for the Skill tool for this step, even though "orchestrator" is the natural word for what it does — this environment's bundled `anthropic-skills` plugin ships a same-named generic skill that has been served instead of this repo's own more than once, including after the `r-` rename below was already live (see `robot/ARCHITECTURE.md` → robot/ folder → Naming note). A literal `Read` on the exact path is the only invocation confirmed to reliably reach this repo's version.

The orchestrator will output reply text but will NOT send it. Take that output as the content to send in Step 5.

---

## Step 5 — Send

Send each piece of content to Rob (see `robot/telegram.md` for send mechanics of the current channel). Send multiple messages separately, in sequence, to `chat_id`.

---

## Step 6 — Update state

Write `messenger-state.json` to Drive (see `robot/ARCHITECTURE.md` → Persistent state for the write procedure):
- `chat_id`: the bootstrapped or existing chat id
- `last_update_id`: the highest `update_id` seen this run (or unchanged if nothing new was fetched)

Each run is an independent session with no memory of prior runs — the only continuity is this file in Drive.
