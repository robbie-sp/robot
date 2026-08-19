# Interaction Logging

Every interaction robot processes — inbound messenger messages, outbound replies, routine triggers — gets one log entry. The orchestrator (`.claude/skills/r-orchestrator/SKILL.md`) is the single point that writes log entries, the same way `r-messenger` is the single point that sends messages.

---

## Storage

Log files live in the same Drive folder as state (`Robot State`, ID `1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv` — see `robot/ARCHITECTURE.md` → Persistent state), read/written per `robot/drive-state-io.md`.

**Filename:** `robot-log-<YYYY-MM>.jsonl`, one file per calendar month (UTC) — e.g. `robot-log-2026-08.jsonl`. Monthly rotation keeps each file's size (and therefore each write's re-upload cost) bounded, since there's no true partial-append — every write re-sends the whole file's content, whether it lands as an in-place update or (the first write of a new month) a brand-new file (see below).

**Format:** JSON Lines — one JSON object per line, newline-terminated. Not a single JSON document, so use `contentMimeType: 'text/plain'` when writing (not `application/json`).

---

## Log entry schema

```json
{
  "timestamp": "2026-08-02T07:30:04Z",
  "trigger": "messenger-inbound",
  "direction": "inbound",
  "skills": ["r-messenger", "r-orchestrator", "r-scheduler"],
  "domain": "scheduler",
  "summary": "Rob asked: what's on today? -> replied with 3 events",
  "outcome": "ok",
  "ref": "123456"
}
```

| Field | Value |
|---|---|
| `timestamp` | UTC ISO8601 |
| `trigger` | `messenger-inbound` \| `routine:morning-brief` \| `routine:weekly-digest` \| `local-session` |
| `direction` | `inbound` (Rob→robot) \| `outbound` (robot→Rob) \| `internal` (routine ran, nothing sent) |
| `skills` | ordered list of skills invoked for this interaction |
| `domain` | `scheduler` \| `kid-admin` \| `fitness` — omit if the orchestrator handled it directly |
| `summary` | short plain-text description of the instruction/action and outcome — not a verbatim transcript |
| `outcome` | `"ok"` \| `"warning: <detail>"` \| `"error: <detail>"` |
| `ref` | The messenger channel's message/update id if one is involved, else omit |

**Outcome severity:**
- `ok` — completed with nothing notable.
- `warning: <detail>` — completed, but something was degraded or worth a human look: a retried call, partial/unexpected data, a fallback path used, stale state detected. Not worth interrupting Rob immediately, but worth surfacing.
- `error: <detail>` — the interaction did not complete as intended (a failed API call, an exception, an inability to send).

**How a domain skill signals a warning:** append a final line to its returned output: `[WARNING: <short detail>]`. The orchestrator strips this line before forwarding the rest of the content to Rob, and folds `<short detail>` into that log entry's `outcome`. No marker line present means `ok`, unless the orchestrator itself detects a failure (e.g. a tool call throwing), in which case it logs `error: <detail>` directly.

**How a domain skill signals an error:** same mechanism, `[ERROR: <short detail>]` instead of `[WARNING: ...]` — same stripping and folding, mapped to `outcome: error: <detail>`. This matters specifically for domain skills invoked as subagents (see `.claude/skills/r-orchestrator/SKILL.md`): the orchestrator can no longer directly witness an internal tool call throwing once the domain skill runs in an isolated context, so a subagent that hits an unrecoverable failure must say so explicitly in its returned text rather than relying on the orchestrator to notice.

---

## Flagging

Logging a warning or error isn't enough on its own — Rob needs to actually notice. Two mechanisms, both implemented in `.claude/skills/r-orchestrator/SKILL.md` (this file defines the rule; the orchestrator file defines the mechanics):

- **Errors are flagged immediately.** Any run that logs an `error: ...` outcome triggers a messenger alert to Rob in that same run, prefixed `⚠️ Robot error:`.
- **Warnings are flagged weekly.** The Sunday weekly-digest routine additionally scans the trailing 7 days of log entries for `warning: ...` outcomes and sends a rollup if any are found. Silence that week means no warnings, not that the check didn't run.

---

## Append mechanics

Reads and in-place updates go through `robot/scripts/drive_client.py` (see `robot/drive-state-io.md` for the general procedure). Logging is the one place that still hits the MCP `create_file` fallback on a predictable, recurring basis — not just a rare first-time case — since `robot-log-<YYYY-MM>.jsonl`'s filename genuinely changes every calendar month.

**Appending an entry:**
1. `python3 robot/scripts/drive_client.py read robot-log-<current YYYY-MM>.jsonl` via Bash.
2. Exit `0`: existing text on stdout. Exit `3`: no file for this month yet — start with empty content (first entry of the month).
3. Append the new entry as a new line: `existing_content + json.dumps(entry) + "\n"`.
4. Write the appended content to a temp file, then:
   - If Step 1 returned exit `0` (file already existed): `python3 robot/scripts/drive_client.py update robot-log-<YYYY-MM>.jsonl <temp-file>` — true in-place update, same file id, no new version.
   - If Step 1 returned exit `3` (first entry of a new month): MCP `create_file` with `title: 'robot-log-<YYYY-MM>.jsonl'`, `parentId: '1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv'`, `textContent: <appended content>`, `contentMimeType: 'text/plain'`, `disableConversionToGoogleType: true`.

Batch entries where possible (e.g. an orchestrator run that produces several log-worthy steps) rather than doing one Drive round-trip per entry.

**Behavior change from the old create-new + read-latest pattern:** within a month, every append after the first is now a true in-place update instead of a brand-new version — no more accumulating a file per write during the month. The first entry of each month is still a create (a genuinely new filename), so that part is unchanged. Cost shape is the same either way (whole month's content re-fetched and re-written each time), so this isn't a regression — just fewer stale intermediate versions to clear out by hand. The final version of each month's log is still worth keeping as history rather than being periodically wiped, same as before.
