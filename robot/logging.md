# Interaction Logging

Every interaction robot processes — inbound messenger messages, outbound replies, routine triggers — gets one log entry. The orchestrator (`robot/r-orchestrator/SKILL.md`) is the single point that writes log entries, the same way `r-messenger` is the single point that sends messages.

---

## Storage

Log files live in the same Drive folder as state (`Robot State`, ID `1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv` — see `robot/ARCHITECTURE.md` → Persistent state), using the Google Drive MCP connector.

**Filename:** `robot-log-<YYYY-MM>.jsonl`, one file per calendar month (UTC) — e.g. `robot-log-2026-08.jsonl`. Monthly rotation keeps each file's size (and therefore each write's re-upload cost) bounded, since the Drive connector has no update/append tool and every write re-creates the whole file (see below).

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

**How a domain skill signals an error:** same mechanism, `[ERROR: <short detail>]` instead of `[WARNING: ...]` — same stripping and folding, mapped to `outcome: error: <detail>`. This matters specifically for domain skills invoked as subagents (see `robot/r-orchestrator/SKILL.md`): the orchestrator can no longer directly witness an internal tool call throwing once the domain skill runs in an isolated context, so a subagent that hits an unrecoverable failure must say so explicitly in its returned text rather than relying on the orchestrator to notice.

---

## Flagging

Logging a warning or error isn't enough on its own — Rob needs to actually notice. Two mechanisms, both implemented in `robot/r-orchestrator/SKILL.md` (this file defines the rule; the orchestrator file defines the mechanics):

- **Errors are flagged immediately.** Any run that logs an `error: ...` outcome triggers a messenger alert to Rob in that same run, prefixed `⚠️ Robot error:`.
- **Warnings are flagged weekly.** The Sunday weekly-digest routine additionally scans the trailing 7 days of log entries for `warning: ...` outcomes and sends a rollup if any are found. Silence that week means no warnings, not that the check didn't run.

---

## Append mechanics

The Drive MCP connector has no update or delete tool — only `create_file`. Logging reuses the same create-new + read-latest pattern as state files (`robot/ARCHITECTURE.md` → Persistent state), applied to accumulated text instead of a JSON object.

**Appending an entry:**
1. `search_files` with `parentId = '1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv' and title = 'robot-log-<current YYYY-MM>.jsonl'`
2. If multiple results, take the one with the greatest `modifiedTime`
3. If found: `download_file_content` and base64-decode to get existing text. If not found: start with empty content (first entry of the month).
4. Append the new entry as a new line: `existing_content + json.dumps(entry) + "\n"`
5. `create_file` with `title: 'robot-log-<YYYY-MM>.jsonl'`, `parentId: '1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv'`, `textContent: <appended content>`, `contentMimeType: 'text/plain'`, `disableConversionToGoogleType: true`

Batch entries where possible (e.g. an orchestrator run that produces several log-worthy steps) rather than doing one Drive round-trip per entry.

**Known tradeoff:** each write re-uploads the whole month's log so far, and the previous version isn't deleted — same accepted tradeoff as state files. Within a month, stale intermediate versions can be cleared out by hand in the Drive folder; unlike state files, the final version of each month's log is worth keeping as history rather than being periodically wiped.
