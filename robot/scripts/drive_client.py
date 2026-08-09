#!/usr/bin/env python3
"""Direct (non-MCP) Google Drive API v3 access, via a service account.

Shared across every domain in this repo (see robot/drive-state-io.md for
the canonical read/update/create procedure this backs). This module exists
because the Drive MCP connector's download_file_content always returns
base64, which has to pass through a Claude session's own context to get
decoded, and because the connector has no update tool at all -- every
write accumulates as a new file version. A direct API call never surfaces
raw content in a session's context, and files.update edits a file in
place, no new version.

Auth: GOOGLE_SERVICE_ACCOUNT_JSON in the environment, holding the full GCP
service-account JSON key as one string. Unlike Hevy's rotating refresh
token, this credential is static -- it doesn't need to be re-persisted
after use.

Confirmed live (see fitness-hevy-sync's Phase 1 spike, robot/drive-state-io.md):
the service account can read anything shared with it and can files.update
an *existing* file, but files.create fails 403 storageQuotaExceeded --
service accounts have no Drive storage quota on a personal/consumer
Google account. Creating a brand-new file always needs Rob's own identity
via the MCP create_file tool instead -- this module deliberately doesn't
attempt it.

Usable two ways:
  - As a module: `import drive_client` (scripts with their own logic, e.g.
    .claude/skills/fitness-hevy-sync/hevy_sync.py,
    .claude/skills/fitness-garmin-sync/garmin_sync.py).
  - As a CLI, for prose-driven SKILL.md steps invoked via Bash:
      python3 drive_client.py read <filename>
      python3 drive_client.py update <filename> <content-file-path>
    Exit codes: 0 = success, 3 = file not found (caller should treat a
    `read` miss as first-run-with-defaults, and an `update` miss as
    "fall back to MCP create_file, this is a genuine first-time create"),
    1 = error.
"""

import argparse
import json
import os
import sys

DRIVE_API = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"
SCOPES = ["https://www.googleapis.com/auth/drive"]
ROBOT_STATE_FOLDER_ID = "1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv"


def _get_session():
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession

    key_json = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]
    info = json.loads(key_json)
    creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    return AuthorizedSession(creds)


def search_latest(name, parent_id=ROBOT_STATE_FOLDER_ID):
    """Return (file_id, modifiedTime) for the most recently modified file
    matching `name` inside Drive folder `parent_id`, or None if not found."""
    session = _get_session()
    q = f"name = '{name}' and '{parent_id}' in parents and trashed = false"
    resp = session.get(
        f"{DRIVE_API}/files",
        params={"q": q, "fields": "files(id,modifiedTime)", "orderBy": "modifiedTime desc"},
        timeout=15,
    )
    resp.raise_for_status()
    files = resp.json()["files"]
    if not files:
        return None
    return files[0]["id"], files[0]["modifiedTime"]


def read_latest_by_name(name, parent_id=ROBOT_STATE_FOLDER_ID):
    """Return the text content of the most recently modified file matching
    `name` inside Drive folder `parent_id`, or None if not found."""
    found = search_latest(name, parent_id)
    if found is None:
        return None
    file_id, _ = found

    session = _get_session()
    # alt=media returns the raw file bytes directly as the response body --
    # no base64 layer, unlike the MCP connector's download_file_content.
    resp = session.get(f"{DRIVE_API}/files/{file_id}", params={"alt": "media"}, timeout=15)
    resp.raise_for_status()
    return resp.text


def update_file(file_id, content):
    """Overwrite an existing file's content in place. Raises on failure."""
    session = _get_session()
    resp = session.patch(
        f"{DRIVE_UPLOAD_API}/files/{file_id}",
        params={"uploadType": "media"},
        data=content.encode("utf-8"),
        timeout=15,
    )
    resp.raise_for_status()


def update_latest_by_name(name, content, parent_id=ROBOT_STATE_FOLDER_ID):
    """Find the latest file matching `name` and update it in place.
    Returns the file id on success, None if no matching file exists yet
    (caller should fall back to MCP create_file for a genuine first-time
    create -- this module can't create files, see module docstring)."""
    found = search_latest(name, parent_id)
    if found is None:
        return None
    file_id, _ = found
    update_file(file_id, content)
    return file_id


def _cli_read(args):
    try:
        content = read_latest_by_name(args.name, args.parent)
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 1
    if content is None:
        return 3
    sys.stdout.write(content)
    return 0


def _cli_update(args):
    with open(args.content_file, "r", encoding="utf-8") as f:
        content = f.read()
    try:
        file_id = update_latest_by_name(args.name, content, args.parent)
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        return 1
    if file_id is None:
        return 3
    print(json.dumps({"status": "ok", "file_id": file_id}))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_read = sub.add_parser("read", help="Print a file's latest content to stdout")
    p_read.add_argument("name")
    p_read.add_argument("--parent", default=ROBOT_STATE_FOLDER_ID)
    p_read.set_defaults(func=_cli_read)

    p_update = sub.add_parser("update", help="Overwrite a file's content in place")
    p_update.add_argument("name")
    p_update.add_argument("content_file")
    p_update.add_argument("--parent", default=ROBOT_STATE_FOLDER_ID)
    p_update.set_defaults(func=_cli_update)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
