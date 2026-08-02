# Whapi `/messages/list` self-chat bug — tracking

> Working doc for an open issue with a workaround in place. Delete this file once Whapi confirms a fix and the revert below has been applied, or once it's confirmed permanent and this is folded into `whatsapp.md`'s history.

## Issue

`GET /messages/list` and `GET /messages/list/{chat_id}` return `{"messages":[],"total":0}` for the Note-to-Self chat (`447450000487@s.whatsapp.net`) under every time window tested — including a message the API itself sent seconds earlier and confirmed `sent: true`. Meanwhile `GET /chats/{chat_id}`'s `last_message` field correctly reflects the same chat in real time.

Ruled out during diagnosis (2026-08-02): wrong chat_id, URL-encoding of `@`, indexing delay, general "WhatsApp doesn't sync self-chat to linked devices" (Blueticks' browser-based engine polled Note-to-Self successfully in production on 2026-08-01, before it was retired for the browser-must-stay-open cost issue — see git history / `whatsapp.md`). This looks like a gap specific to Whapi's `/messages/list` indexing for self-chat, not a WhatsApp platform limitation.

## Status

- **2026-08-02:** Bug report drafted for Rob to send to Whapi support (support@whapi.cloud / chat widget) — not yet confirmed sent or answered.
- No response from Whapi yet. Update this section when they reply.

## Current workaround (live)

Inbound polling uses `/chats/{chat_id}` → `last_message` instead of `/messages/list`. Implemented in:
- [`robot/whatsapp-skill/SKILL.md`](whatsapp-skill/SKILL.md) — Steps 2–3
- [`robot/whatsapp.md`](whatsapp.md) — Inbound section and Limitations
- [`robot/whatsapp-skill/evals/evals.json`](whatsapp-skill/evals/evals.json) — eval #3, rewritten for single-message visibility

**Cost of the workaround:** only the single most recent message per chat is visible per poll — no backlog. Two Rob-authored messages within one polling hour means the first is silently missed. Accepted as a known limitation at current (hourly) polling cadence.

## If Whapi fixes `/messages/list` for self-chat

Revert to full-history polling:
1. `robot/whatsapp-skill/SKILL.md` Step 2 — swap back to `GET /messages/list/{chat_id}?time_from=<unix(last_polled_at)>&sort=asc`.
2. `robot/whatsapp-skill/SKILL.md` Step 3 — back to "remove any message whose ID is in `robot_sent_ids`; process what remains, oldest first" (drop the single-message/timestamp-comparison logic).
3. `robot/whatsapp.md` — remove the `/chats` explanation and the "only the latest message per poll" limitation line.
4. `robot/whatsapp-skill/evals/evals.json` eval #3 — restore the original two-message cancellation scenario (see git history for this file around commit `1d0856e` for the prior version).
5. Delete this file.
