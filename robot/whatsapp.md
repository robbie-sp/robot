# WhatsApp Channel

robot communicates with Rob via WhatsApp using the Blueticks MCP connector. This is the primary mobile interface for outbound messages (briefings, reminders, confirmations) and inbound instructions (Rob messages robot).

---

## Connector

**MCP endpoint:** `https://api.blueticks.co/mcp`  
**Connected via:** Claude Settings → Connectors (OAuth, no API key stored)  
**Runs on:** Rob's personal WhatsApp number (via Blueticks hosted engine)

The connector exposes 9 tool families: `chats`, `scheduled_messages`, `groups`, `campaigns`, `audiences`, `contacts`, `webhooks`, `engine`, `utils`.

---

## Channel pattern: Note to Self

The designated channel between Rob and robot is WhatsApp's **Note to Self** thread (messaging your own number). This is the single shared thread for all Rob ↔ robot communication.

- **robot → Rob:** Send a WhatsApp message to Rob's own number. It appears as a self-message.
- **Rob → robot:** Rob types in the Note to Self thread. An inbound polling Routine picks it up.

This keeps all robot comms in one place, separate from normal WhatsApp conversations.

---

## Outbound (robot sends to Rob)

Use the Blueticks `send` tool targeting Rob's own WhatsApp number. robot should:

- Keep messages concise — WhatsApp is for summaries and decisions, not long reports
- Use plain text; avoid markdown (renders as raw characters on WhatsApp)
- For morning briefs: send the key bullets only; link to detail if needed
- For reminders: one line — what, when, any action needed from Rob
- For confirmation requests: state the proposed action clearly, ask yes/no or give options

Rob's number for self-message: **447450000487@c.us** (+44 7450 000 487)

---

## Inbound (Rob sends to robot)

Rob types in the Note to Self thread. Because WhatsApp doesn't push to Claude, robot checks for new messages via a scheduled polling Routine.

**Polling Routine:** runs hourly (cloud-hosted; Claude Code Routine schedule triggers have a one-hour minimum interval, so this is as frequent as it can be).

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
- **Send requires the connector to be reachable.** If the Blueticks engine is disconnected, queued sends won't fire until reconnected. Check the `engine` tool if sends are failing.
- **14-day re-link.** WhatsApp requires the primary phone to authenticate every 14 days to keep linked devices active. Put a recurring reminder for this.
- **Personal number.** This runs on Rob's own WhatsApp. Do not use it for bulk sends or cold contact — WhatsApp's terms prohibit auto-messaging behaviour.

---

## Sending a message (quick reference)

```
Send a WhatsApp to [Rob's number] saying: "[message text]"
```

For scheduled sends:
```
Schedule a WhatsApp to [Rob's number] at [time] saying: "[message text]"
```
