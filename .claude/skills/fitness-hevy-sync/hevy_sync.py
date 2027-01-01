#!/usr/bin/env python3
"""Refresh Hevy auth and pull workout history via the unofficial API.

Usage:
    python3 hevy_sync.py

Self-fetches its own inputs -- no CLI args, no HEVY_ACCESS_TOKEN/
HEVY_REFRESH_TOKEN env vars. Reads fitness-log.json directly from the
Robot State Drive folder via robot/scripts/drive_client.py (a direct,
non-MCP Drive API read using GOOGLE_SERVICE_ACCOUNT_JSON), extracts
hevy_auth and the set of hevy_id values already present in sessions itself.

Prints one JSON object to stdout on success:
    {"hevy_auth": {"access_token", "refresh_token", "expires_at"},
     "new_sessions": [...]}

new_sessions is sorted oldest-first and already in fitness-log.json's
session shape (see fitness/CONTEXT.md).

On any failure -- the Drive fetch itself, refresh rejected, a fetch
failing, a network error -- prints {"error": "<code or message>"} (plus
"hevy_auth" if the refresh itself succeeded before a later step failed)
and exits 1. Never hangs: every request has a fixed timeout.
"DriveFetchFailed" means fitness-log.json couldn't be read (check
GOOGLE_SERVICE_ACCOUNT_JSON / the service account's folder access).
"InvalidRefreshToken" means the stored refresh token is dead and Hevy
needs re-bootstrapping (fitness/plans/01-hevy-integration.md Step 1), not
a transient error.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "robot", "scripts"))
import drive_client

API = "https://api.hevyapp.com"
TIMEOUT_SECONDS = 15
ROBOT_STATE_FOLDER_ID = "1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv"
FITNESS_LOG_FILENAME = "fitness-log.json"


def call(method, path, access_token=None, body=None):
    headers = {
        "accept": "application/json, text/plain, */*",
        "x-api-key": "shelobs_hevy_web",
        "hevy-platform": "web",
        "x-client-time": f"{time.time():.3f}",
    }
    if access_token:
        headers["authorization"] = f"Bearer {access_token}"
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["content-type"] = "application/json"
    request = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            payload = {"error": f"HTTP {e.code}"}
        return e.code, payload


def refresh_tokens(access_token, refresh_token):
    status, response = call(
        "POST", "/auth/refresh_token",
        access_token=access_token,
        body={"refresh_token": refresh_token},
    )
    if status != 200:
        return None, response.get("error", f"HTTP {status}")
    hevy_auth = {
        "access_token": response["access_token"],
        "refresh_token": response["refresh_token"],
        "expires_at": response["expires_at"],
    }
    return hevy_auth, None


def fetch_all_workouts(access_token):
    status, feed = call("GET", "/feed_workouts_paged", access_token=access_token)
    if status != 200:
        return None, feed.get("error", f"HTTP {status}")
    status, batch = call("GET", "/workouts_batch/0", access_token=access_token)
    if status != 200:
        return None, batch.get("error", f"HTTP {status}")

    merged = {}
    for workout in batch + feed.get("workouts", []):
        merged[workout["id"]] = workout
    return merged, None


def transform(workout):
    exercises = []
    for exercise in workout.get("exercises", []):
        sets = [
            {"weight_kg": s.get("weight_kg"), "reps": s.get("reps")}
            for s in exercise.get("sets", [])
        ]
        exercises.append({"title": exercise.get("title"), "sets": sets})
    date = time.strftime("%Y-%m-%d", time.gmtime(workout["start_time"]))
    return {
        "date": date,
        "type": "strength",
        "source": "hevy",
        "hevy_id": workout["id"],
        "exercises": exercises,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        raw = drive_client.read_latest_by_name(FITNESS_LOG_FILENAME, ROBOT_STATE_FOLDER_ID)
    except Exception as e:
        print(json.dumps({"error": "DriveFetchFailed", "detail": str(e)}))
        return 1
    if raw is None:
        print(json.dumps({"error": "DriveFetchFailed", "detail": f"{FITNESS_LOG_FILENAME} not found"}))
        return 1

    state = json.loads(raw)
    stored_auth = state.get("hevy_auth")
    if not stored_auth:
        print(json.dumps({"error": "DriveFetchFailed", "detail": "fitness-log.json has no hevy_auth"}))
        return 1
    known_ids = {s["hevy_id"] for s in state.get("sessions", []) if s.get("source") == "hevy"}

    hevy_auth, error = refresh_tokens(stored_auth["access_token"], stored_auth["refresh_token"])
    if error:
        print(json.dumps({"error": error}))
        return 1

    merged, error = fetch_all_workouts(hevy_auth["access_token"])
    if error:
        print(json.dumps({"error": error, "hevy_auth": hevy_auth}))
        return 1

    new_sessions = [transform(w) for wid, w in merged.items() if wid not in known_ids]
    new_sessions.sort(key=lambda s: s["date"])

    print(json.dumps({"hevy_auth": hevy_auth, "new_sessions": new_sessions}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
