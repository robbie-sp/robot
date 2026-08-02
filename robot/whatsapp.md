# WhatsApp Channel

robot communicates with Rob via WhatsApp using the Whapi.Cloud REST API. This is the primary mobile interface for outbound messages (briefings, reminders, confirmations) and inbound instructions (Rob messages robot).

---

## Connector

**Base URL:** `https://gate.whapi.cloud`
**Auth:** `Authorization: Bearer $WHAPI_TOKEN` header on every request — no MCP connector, called directly via `curl` from Bash inside the skill.
**Runs on:** Rob's personal WhatsApp number (via Whapi.Cloud's cloud-hosted channel — no browser or server required)

`WHAPI_TOKEN` must be set in two places:
- A local, gitignored `.env` for interactive Claude Code sessions (`.gitignore` already covers `.env`/`*.env`)
- A Routine environment variable in the `claude.ai/code` Environment settings for this repo, so cloud Routines can read it

Note: Anthropic's Routine environment-variable UI generically warns against storing secrets/credentials there. This repo is private and single-user, so the risk is accepted — just don't extend this pattern to a shared or multi-user environment without reconsidering.

---

## Channel pattern: Note to Self

The designated channel between Rob and robot is WhatsApp's **Note to Self** thread (messaging your own number). This is the single shared thread for all Rob ↔ robot communication.

- **robot → Rob:** Send a WhatsApp message to Rob's own number. It appears as a self-message.
- **Rob → robot:** Rob types in the Note to Self thread. An inbound polling Routine picks it up.

This keeps all robot comms in one place, separate from normal WhatsApp conversations.

Rob's chat ID for self-message: **447450000487@s.whatsapp.net** (+44 7450 000 487)

---

## Outbound (robot sends to Rob)

```bash
curl -s -X POST "https://gate.whapi.cloud/messages/text" \
  -H "Authorization: Bearer $WHAPI_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"to": "447450000487@s.whatsapp.net", "body": "<message text>"}'
```

The response's `message.id` is the value to save to `robot_sent_ids` in the state file.

robot should:

- Keep messages concise — WhatsApp is for summaries and decisions, not long reports
- Use plain text; avoid markdown (renders as raw characters on WhatsApp)
- For morning briefs: send the key bullets only; link to detail if needed
- For reminders: one line — what, when, any action needed from Rob
- For confirmation requests: state the proposed action clearly, ask yes/no or give options

---

## Inbound (Rob sends to robot)

Rob types in the Note to Self thread. Because WhatsApp doesn't push to Claude, robot checks for new messages via a scheduled polling Routine.

**Polling Routine:** runs hourly (cloud-hosted; Claude Code Routine schedule triggers have a one-hour minimum interval, so this is as frequent as it can be).

```bash
curl -s -H "Authorization: Bearer $WHAPI_TOKEN" \
  "https://gate.whapi.cloud/messages/list/447450000487@s.whatsapp.net?time_from=<unix timestamp of last check>&sort=asc"
```

`time_from` takes a Unix timestamp (convert `last_polled_at` from the state file). Results include both directions of the thread — filter out robot's own messages by checking each result's `id` against `robot_sent_ids` (see whatsapp-skill/SKILL.md).

The Routine should:
1. Read the Note to Self thread, fetching messages since the last check timestamp
2. If no new messages, do nothing
3. If new messages exist, process them as instructions
4. Reply in the same thread with the result or a confirmation request

**Inbound message conventions:**
- Plain instructions: "Remind me to call the school at 3pm" → create a scheduled reminder
- Questions: "What's on my calendar today?" → fetch and reply
- Confirmations: "Yes" / "Go ahead" → execute the pending action robot proposed
- Cancellations: "Cancel" / "No" → drop the pending action

---

## Limitations

- **Not real-time inbound.** robot only reads new instructions once an hour (the minimum interval for a cloud Routine schedule trigger). For urgent matters, use Claude directly.
- **Free-tier request budget.** The Whapi.Cloud sandbox plan allows 150 messages/day and 5 active conversations/month (a single Note-to-Self thread is well within both), but caps at **1,000 API requests/month total**. Hourly polling alone uses roughly 720 requests/month, leaving a modest margin for sends — fine at current volume, but if usage grows materially the next tier is $29–40/month.
- **Occasional re-authentication.** Like other WhatsApp Web-linked sessions, the channel may occasionally need re-verification via the Whapi dashboard/QR relink if it goes stale. Exact interval isn't documented by Whapi — check the channel health status if sends start failing.
- **Send requires the channel to be reachable.** If the Whapi channel is disconnected, sends will fail until relinked — check the channel status in the Whapi dashboard if sends are failing.
- **Personal number.** This runs on Rob's own WhatsApp. Do not use it for bulk sends or cold contact — WhatsApp's terms prohibit auto-messaging behaviour.

---

## Sending a message (quick reference)

```bash
curl -s -X POST "https://gate.whapi.cloud/messages/text" \
  -H "Authorization: Bearer $WHAPI_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"to": "447450000487@s.whatsapp.net", "body": "[message text]"}'
```
