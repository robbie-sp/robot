# Drive state I/O

How every domain reads and writes its persistent state files (the `Robot State` Drive folder, ID `1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv` — see `robot/ARCHITECTURE.md` → Persistent state for the file list). Every `SKILL.md` step that reads or writes a state file points here for the mechanics rather than restating them — same pattern as `robot/telegram.md` (messenger mechanics) and `robot/logging.md` (log mechanics).

---

## Mechanism

Direct (non-MCP) Google Drive API v3 access, via a GCP service account — `robot/scripts/drive_client.py`. This exists because the Drive MCP connector's `download_file_content` always returns base64 (expensive/fragile to decode through a session's own context for anything non-trivial in size) and has no update tool at all (every write accumulates as a new file version, never cleaned up automatically).

**Credential:** `GOOGLE_SERVICE_ACCOUNT_JSON` in the environment — the full GCP service-account JSON key as one string, set as both a Routine environment variable and in local `.env`. Unlike Hevy's rotating refresh token, this one is static and doesn't need to be re-persisted after use. The service account (`robot-835@stu-app-491715.iam.gserviceaccount.com`, project `stu-app-491715`) has Editor access on the `Robot State` folder. If this credential is ever revoked/rotated, redo the one-time GCP setup (project, enable Drive API, create service account, share the folder) — there's no self-healing fallback.

**Any domain agent that reads/writes Drive state needs `Bash`** (to run the CLI below) plus that env var — see each domain's `.claude/agents/<domain>.md`. Python deps (`google-auth`, `requests`) are provisioned automatically into a session venv by `.claude/hooks/session-start.sh` — see `robot/scripts/requirements.txt` for the full list and why this is a hook rather than a per-step `pip install` (the system's Debian-managed `cryptography`/`cffi` is broken; a hook-provisioned venv sidesteps it once per session instead of every future `pip install` silently reproducing the crash).

**Why file creation is the one thing this can't do:** confirmed live — `files.create` fails `403 storageQuotaExceeded`. Google Drive service accounts get zero storage quota on a personal/consumer Google account; every file they create is charged against their own (nonexistent) quota. The only two ways to give a service account create-capable storage — Shared Drives, or domain-wide delegation — both require a Google Workspace domain, which doesn't apply to Rob's personal account. `files.update` on a file already owned by Rob works fine (doesn't touch the service account's quota) — confirmed end-to-end, same file id throughout, no new version created.

**Why trashing/deleting is also one this can't do:** confirmed live — `files.update` with `{"trashed": true}` on a file owned by Rob fails `403 insufficientFilePermissions`, even though the same service account can overwrite that file's *content* fine. `files.get?fields=capabilities` on one of these files shows `canTrash: false, canDelete: false` for the service account despite it holding `writer` role (inherited from the folder share) — personal (non-Workspace) Google Drive doesn't let a non-owner writer trash a file, full stop; there's no API workaround. Only Rob's own identity (browser session, or an OAuth-as-Rob credential) can trash/delete. See "Duplicate cleanup" below.

---

## Procedure

**Read:**
```bash
python3 robot/scripts/drive_client.py read <filename>
```
- Exit `0` — file content on stdout (raw text, no base64 decode needed).
- Exit `3` — not found. Treat as first run: use that file's documented defaults (each `SKILL.md` step already says what "first run" means for its own state shape).
- Exit `1` — error (stderr has detail). Hard stop, not a silent fallback.

**Update** (the file already exists — true for every state file today):
```bash
python3 robot/scripts/drive_client.py update <filename> <content-file-path>
```
Write the new content to a temp file first (e.g. via Bash), then run the command above.
- Exit `0` — updated in place, same file id, no new version created.
- Exit `3` — no matching file found. Shouldn't happen if a read earlier in the same run already succeeded; if it does, fall through to Create below.
- Exit `1` — error.

**Create** (first-time only — rare for the state files listed in `robot/ARCHITECTURE.md` § Persistent state, since they already exist; genuinely recurring for `robot-log-<YYYY-MM>.jsonl`'s first entry of every new calendar month, see `robot/logging.md`):

MCP `create_file` — `title: '<filename>'`, `parentId: '1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv'`, `textContent: <content>`, `contentMimeType: 'application/json'` (or `'text/plain'` for the JSONL log), `disableConversionToGoogleType: true`. This is the one path the service account structurally cannot do (see above) — every domain agent keeps the MCP `create_file` tool for exactly this fallback, even though every other Drive MCP tool (`search_files`, `download_file_content`, `read_file_content`, `get_file_metadata`, `get_file_permissions`, `copy_file`, `list_recent_files`) has been dropped from each domain's tool list as dead capability now that `drive_client.py` handles search+read+update internally.

---

## Duplicate cleanup

Before the migration to this direct-API mechanism, every write to a state/log file went through the old create-new + read-latest pattern (MCP `create_file` on every write, never an in-place update), so each file accumulated one Drive object per write instead of ever being edited in place. That's structurally fixed now — `update_latest_by_name` above always does a true `files.update` on the same file id — so no *new* duplication accumulates going forward. Reading "the latest" (`search_latest`, sorted by `modifiedTime desc`) has always picked the right one regardless, so the old duplication was Drive storage clutter, not a correctness bug at read time.

**One-time cleanup done 2026-08-09:** the pre-migration backlog (`messenger-state.json` ~66 copies, `whatsapp-state.json` ~58, `robot-log-2026-08.jsonl` 13, `scheduler-state.json` 5, `fitness-log.json` 6, `kid-admin-state.json` 4, `robot-log-test.jsonl` 2 — ~154 stale files total) was cleared out via a browser session signed in as Rob (Drive UI multi-select + trash, driven through Claude in Chrome), keeping only the newest copy of each name. Verified after via `sweep --dry-run` reporting zero remaining duplicate groups.

`drive_client.py` has tooling to find and clear these out if it recurs:
```bash
python3 robot/scripts/drive_client.py list <filename>            # every live copy of one name, newest first
python3 robot/scripts/drive_client.py dedupe <filename> --dry-run # preview: what would be trashed for one name
python3 robot/scripts/drive_client.py sweep --dry-run             # preview: every name in the folder with >1 copy
```
`list`/`dedupe --dry-run`/`sweep --dry-run` all work fine with the service account (read-only). Actually trashing (`dedupe`/`sweep` without `--dry-run`) will 403 for the reasons above — **the service account cannot execute the cleanup itself.** It needs to run with Rob's own Drive credentials instead (e.g. a browser session already signed in as Rob, or a one-off OAuth-as-Rob token) — not a capability this repo's Routines have today, so this is a manual/interactive-session task, not something to wire into a scheduled Routine. Note the Drive search UI paginates lazily: after trashing a visible batch, re-check with a fresh `sweep --dry-run` (or reload the search page) before concluding a name is fully clean — a UI list that looks empty may just not have loaded the rest yet.

---

## Scripts that self-fetch instead of being handed state

Some scripts (`.claude/skills/fitness-hevy-sync/hevy_sync.py`, `.claude/skills/fitness-garmin-sync/garmin_sync.py`) import `drive_client` directly as a Python module rather than shelling out to the CLI, and read their own inputs from `fitness-log.json` rather than being passed them by a caller — see each script's own docstring and `fitness/CONTEXT.md` for why. They only ever call `read_latest_by_name`, never `update_file` — the caller (`fitness-weekly-review`) still owns the one write for that file per run.
