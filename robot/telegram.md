# Telegram Channel

robot communicates with Rob via Telegram using Telegram's official Bot API. This is the primary mobile interface for outbound messages (briefings, reminders, confirmations) and inbound instructions (Rob messages robot).

> This is the active channel as of the WhatsApp→Telegram migration. `robot/whatsapp.md` documents the previous channel, kept in place (unused by live routing) as a rollback — see that file's own note and `robot/ARCHITECTURE.md` history if it's still present.

---

## Connector

**Base URL:** `https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN` (the token is embedded in the URL path — Bot API convention, not a header)
**Auth:** the bot token itself, issued by BotFather — no separate bearer header
**Runs on:** a dedicated bot account ("robot"), created via BotFather — not Rob's personal Telegram account. Rob's own account ("me") messages the bot directly; this is a normal two-party chat, not a self-message hack.

`TELEGRAM_BOT_TOKEN` and `TELEGRAM_CLAIM_PHRASE` (see Authorization below) must each be set in two places:
- A local, gitignored `.env` for interactive Claude Code sessions (`.gitignore` already covers `.env`/`*.env`)
- A Routine environment variable in the `claude.ai/code` Environment settings for this repo, so cloud Routines can read it

Same accepted-risk note as the previous channel: this repo is private and single-user, so storing these as Routine environment variables is accepted — see `robot/whatsapp.md` for the original reasoning if still present.

---

## One-time setup (Rob only — can't be done by robot)

1. In Telegram, message `@BotFather` → `/newbot` → choose a display name (shown to Rob) and a username ending in `bot` (e.g. `robsteward_bot`).
2. BotFather returns an API token — save it as `TELEGRAM_BOT_TOKEN` in both places listed above.
3. Generate a random claim phrase (not a guessable word or phrase — treat it like a password) and save it as `TELEGRAM_CLAIM_PHRASE` in both places listed above.
4. Send that exact claim phrase as a message to the bot, from Rob's own Telegram account. A bot can never message a user first — Telegram requires the human to open the chat — and this same message is what lets the poll skill capture `chat_id` on its next run (see Authorization below). It doesn't need to be the very first message sent to the bot — any earlier messages (testing, "hi", etc.) are simply discarded as unauthenticated noise once the claim phrase arrives.

Until step 4 is done, the channel has no `chat_id` to send to — outbound sends have nothing to target and inbound polling has nothing authorized to act on.

---

## Authorization

Telegram bot usernames aren't listed or browsable, but they aren't secret — a username can be guessed, scanned for, or leaked (a screenshot, a shared link). Two protections, both implemented in `.claude/skills/r-messenger/SKILL.md` Step 3:

1. **Claim-phrase-gated bootstrap.** `chat_id` isn't set from "whoever messages first" — it's only set once a message's text exactly matches `TELEGRAM_CLAIM_PHRASE`. The poll skill scans the whole batch of pending messages for the phrase, wherever it falls, not just position one — so it works correctly even with unrelated messages (testing, accidental sends) already queued ahead of it. Anything before or including the claim message is discarded, never treated as an instruction.
2. **Per-message chat_id check, every poll, not just at bootstrap.** Once `chat_id` is known, every subsequent poll filters incoming updates to that `chat_id` — a message from any other chat is silently discarded (with a `[WARNING: ...]` noted for the log, so it still surfaces in the weekly digest) rather than processed as an instruction. Outbound replies always go to the stored `chat_id` regardless, so a stranger could never see robot's replies either way — but the real risk this closes is instruction injection, not reply leakage.

If the claim phrase is ever suspected leaked, or `chat_id` needs to be reassigned, clear `chat_id` back to `null` in `messenger-state.json` (Drive) and send a fresh (ideally rotated) claim phrase — same one-time-setup flow as above.

---

## Channel pattern: bot chat

Unlike the previous WhatsApp Note-to-Self setup — which faked a two-party conversation inside a self-message thread, and had to dedupe by message ID because every message showed as `from_me: true` regardless of sender — Telegram gives a real two-party DM out of the box: "robot" (the bot account) and Rob's own account are genuinely different senders. `getUpdates` only ever returns messages sent *to* the bot; it never echoes back the bot's own `sendMessage` calls. No sent-ID dedup list is needed.

- **robot → Rob:** `sendMessage` to Rob's `chat_id`. Appears as a normal message from the bot.
- **Rob → robot:** Rob types in the chat with the bot. An inbound polling Routine picks it up via `getUpdates`.

Rob's `chat_id` is captured once, automatically, on the first poll after step 4 of setup above — see Chat ID bootstrap and Authorization.

---

## Chat ID bootstrap

`chat_id` isn't known in advance (unlike the old setup, where Rob's WhatsApp number was already fixed). It starts `null` in `messenger-state.json` and is captured the first time `getUpdates` returns an update whose text matches `TELEGRAM_CLAIM_PHRASE` — not simply the first update seen (see Authorization above for why). That claim-phrase message itself is discarded, not processed as an instruction; only messages after it, from the now-known `chat_id`, are treated as instructions — no separate bootstrap flow, no manual JSON edit required.

---

## Outbound (robot sends to Rob)

```bash
curl -s -X POST "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/sendMessage" \
  -d "chat_id=$CHAT_ID" \
  --data-urlencode "text=<message text>"
```

The response's `result.message_id` is available if ever needed, but — unlike the WhatsApp setup — there's no need to record it for dedup purposes (see Channel pattern above).

robot should:

- Keep messages concise — Telegram is for summaries and decisions, not long reports
- Use plain text; Telegram supports Markdown/HTML formatting, but this isn't used yet — see `robot/whatsapp.md`-equivalent guidance carried over unchanged for this migration; a formatting upgrade is a separate follow-up, not part of this channel swap
- For morning briefs: send the key bullets only; link to detail if needed
- For reminders: one line — what, when, any action needed from Rob
- For confirmation requests: state the proposed action clearly, ask yes/no or give options

---

## Inbound (Rob sends to robot)

Rob types in the chat with the bot. Because Telegram doesn't push to Claude, robot checks for new messages via a scheduled polling Routine.

**Polling Routine:** runs hourly (cloud-hosted; Claude Code Routine schedule triggers have a one-hour minimum interval, so this is as frequent as it can be — same constraint as before, not specific to the channel).

```bash
curl -s "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getUpdates?offset=<last_update_id + 1>&timeout=0"
```

`getUpdates` returns every update since `offset`, in order — the full backlog, not just the single latest message. This is a direct fix over the previous channel's limitation (see `robot/whapi-messages-list-bug.md` if still present): two messages from Rob inside one polling hour are both seen, not just the second.

`getUpdates` doesn't echo the bot's own sends, so there's no self-message dedup step the way the old WhatsApp channel needed — but a returned update being "not from robot" isn't the same as "from Rob"; see Authorization above for the claim-phrase and chat_id-filter checks that actually establish that, both implemented in `.claude/skills/r-messenger/SKILL.md` Step 3.

**`reply_to_message`.** When Rob uses Telegram's reply gesture (swipe/long-press on a specific message, then reply) instead of just typing a new message, that update's `message.reply_to_message.message_id` names the exact prior message he's answering — robot's own `sendMessage` `result.message_id` from when it sent that message. This is optional on Rob's part (a plain typed message has no `reply_to_message` at all) and is not required for a reply to be actionable — see `.claude/skills/r-orchestrator/SKILL.md` → Open question tracking for how it's used, as a stronger disambiguator, alongside the `recent_messages` fallback.

The Routine should:
1. Read the latest chat state
2. Call `getUpdates` with the stored offset
3. If nothing new, do nothing
4. If there are new, authorized messages (per Authorization above), process each as an instruction, in order
5. Reply in the same chat with the result or a confirmation request

**Inbound message conventions** (unchanged from the previous channel):
- Plain instructions: "Remind me to call the school at 3pm" → create a scheduled reminder
- Questions: "What's on my calendar today?" → fetch and reply
- Confirmations: "Yes" / "Go ahead" → execute the pending action robot proposed
- Cancellations: "Cancel" / "No" → drop the pending action

---

## Limitations

- **Not real-time inbound.** robot only reads new instructions once an hour (the minimum interval for a cloud Routine schedule trigger) — same as before; this is a Routine-platform limit, not specific to Telegram. Real-time delivery via webhook is a deliberately deferred follow-up (would need an external relay to bridge Telegram's webhook push into a Routine trigger — see `RemoteTrigger`).
- **Rate limits.** 1 message/sec per chat, 30 messages/sec globally — far beyond what a single user's briefs/replies need. No monthly request cap, unlike the previous channel's 1,000 req/month.
- **Not end-to-end encrypted.** Bot chats are ordinary Telegram "cloud chats" (server-side stored, encrypted in transit/at rest), not Secret Chats — bots can't participate in Secret Chats at all. Worth knowing since calendar/kids/fitness content flows through it, though the previous channel's cloud-relayed setup wasn't meaningfully more private in practice.
- **Requires the one-time setup above.** Nothing sends, and nothing is authorized to receive, until Rob has created the bot and sent it the claim phrase.

---

## Sending a message (quick reference)

```bash
curl -s -X POST "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/sendMessage" \
  -d "chat_id=$CHAT_ID" \
  --data-urlencode "text=[message text]"
```
