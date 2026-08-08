"""Direct (non-MCP) Google Drive API v3 read access, via a service account.

Read-only, by design -- writes to Drive state files continue through the
Drive MCP connector's create_file tool, called by whichever skill owns the
write (see fitness/CONTEXT.md and robot/ARCHITECTURE.md's Persistent state
section). This module exists because the MCP connector's download_file_content
always returns base64, which has to pass through a Claude session's own
context to get decoded -- expensive and fragile for a file the size of
fitness-log.json. A direct API read never surfaces that content anywhere
except this process's own memory.

Auth: GOOGLE_SERVICE_ACCOUNT_JSON in the environment, holding the full GCP
service-account JSON key as one string. Unlike Hevy's rotating refresh
token, this credential is static -- it doesn't need to be re-persisted
after use.
"""

import json
import os

DRIVE_API = "https://www.googleapis.com/drive/v3"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


def _get_session():
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession

    key_json = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]
    info = json.loads(key_json)
    creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    return AuthorizedSession(creds)


def read_latest_by_name(name, parent_id):
    """Return the decoded text content of the most recently modified file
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

    # alt=media returns the raw file bytes directly as the response body --
    # no base64 layer, unlike the MCP connector's download_file_content.
    resp = session.get(
        f"{DRIVE_API}/files/{files[0]['id']}", params={"alt": "media"}, timeout=15
    )
    resp.raise_for_status()
    return resp.text
