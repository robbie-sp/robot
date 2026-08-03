---
name: kid-admin-email-scan
description: Searches both schools' email domains for new messages, classifies actionable items, and updates kid-admin-state.json. Invoked by other kid-admin mode skills only, not by the orchestrator directly.
---

# Kid-admin — email-scan

Read before acting:
- Domain/kids info and classification rules: `kid-admin/CONTEXT.md`
- State: `kid-admin-state.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

**Step 1 — Read kid-admin-state.json** from Drive (see `robot/ARCHITECTURE.md`
→ Persistent state). No file found = first run: use `last_scanned_at` =
14 days ago, and empty lists for `seen_message_ids`, `open_items`,
`flagged_diary_ids`.

**Step 2 — Search both school domains**

Use Gmail MCP `search_threads` for messages from `gordonbrock.lewisham.sch.uk`
or `prendergast-school.com` since `last_scanned_at` (see CONTEXT.md →
Gmail monitoring scope). Skip any message id already in
`seen_message_ids`.

**Step 3 — Read and classify each new message**

For each new message, use `get_message` (or `get_thread` if more context
is needed) to read the subject and plain-text body. Classify per
CONTEXT.md → Noise-cutting classification rules: actionable categories
are `special-day`, `club`, `homework`, `pt-meeting`, `diary`, or
`routine-change`; anything else is noise and is dropped (not added to
state, not surfaced). Note if the message has an attachment, but do not
attempt to fetch or parse it.

**Step 4 — Update open_items**

For each actionable item found: add or update an entry in `open_items`
(`id`, `kid`, `school`, `category`, `summary`, `deadline_date` and/or
`event_date`, `first_seen`, `status: "open"`). Prune any existing
`open_items` entries whose `deadline_date`/`event_date` has already
passed.

**Step 5 — Identify new diary items**

For any item classified `diary` whose id is not already in
`flagged_diary_ids`, prepare a `[DIARY: <date> | <title> | <notes>]`
trailer line per CONTEXT.md → Diary hand-off protocol, and add its id to
`flagged_diary_ids`.

**Step 6 — Update kid-admin-state.json**

Set `last_scanned_at` to now. Add all newly-seen message ids to
`seen_message_ids` (trim to the most recent ~200). Write the updated
file to Drive (see `robot/ARCHITECTURE.md` → Persistent state). Each run
is an independent session with no memory of prior runs — the only
continuity is this file in Drive.

**Step 7 — Output result**

Output the current `open_items` (after this scan's updates) as
structured data for the calling skill to format, followed by any
`[DIARY: ...]` trailer lines prepared in Step 5. This is your final
output — stop here.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`.
