---
name: whatsapp-inbound-poll
description: Poll Rob's WhatsApp Note to Self thread for new messages and act on them. Use when checking WhatsApp for instructions from Rob, processing inbound WhatsApp messages, or handling replies from Rob via WhatsApp.
---

# WhatsApp Skill

Single point of contact for all WhatsApp I/O. Reads incoming messages from Rob and sends all outgoing messages from robot.

For channel conventions and send mechanics, read: `robot/whatsapp.md`

---

## Entry point

**Route A — Polling task (no prior context)**
You have been triggered by the polling scheduled task. Follow Steps 1–6 in order.

**Route B — Orchestrator hands you content to send**
The orchestrator has finished processing and is passing you content to send to Rob. Skip to Step 5 with that content. Then do Step 6.

---

## Step 1 — Read state

Read `whatsapp-state.json` from Drive (see `robot/ARCHITECTURE.md` → Persistent state for the read procedure):
```json
{
  "last_polled_at": "<ISO timestamp or null>",
  "robot_sent_ids": ["<message ids of messages robot sent>"]
}
```

If no file is found or `last_polled_at` is null, use 70 minutes ago as the since window (polling runs hourly; the extra 10 minutes covers scheduling stagger).

---

## Step 2 — Fetch messages

```bash
curl -s -H "Authorization: Bearer $WHAPI_TOKEN" \
  "https://gate.whapi.cloud/messages/list/447450000487@s.whatsapp.net?time_from=<unix(last_polled_at)>&sort=asc"
```

Convert `last_polled_at` (ISO) to a Unix timestamp for `time_from`. See `robot/whatsapp.md` for full request/response details.

---

## Step 3 — Filter to Rob's messages

Remove any message whose key ID appears in `robot_sent_ids`. What remains is from Rob.

If nothing remains: skip to Step 6.

---

## Step 4 — Call orchestrator

Read and follow `robot/orchestrator/SKILL.md`, passing Rob's messages (oldest first) as input.

The orchestrator will output reply text but will NOT send it. Take that output as the content to send in Step 5.

---

## Step 5 — Send

Send each piece of content to Rob via WhatsApp (see whatsapp.md for send mechanics). Send multiple messages separately, in sequence.

Save each returned `message.id`.

---

## Step 6 — Update state

Write `whatsapp-state.json` to Drive (see `robot/ARCHITECTURE.md` → Persistent state for the write procedure):
- `last_polled_at`: current UTC ISO timestamp
- `robot_sent_ids`: previous list + IDs from Step 5, trimmed to last 100

Each run is an independent session with no memory of prior runs — the only continuity is this file in Drive.
