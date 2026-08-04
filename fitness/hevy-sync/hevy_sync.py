#!/usr/bin/env python3
"""Refresh Hevy auth and pull workout history via the unofficial API.

Usage:
    python3 hevy_sync.py <known_ids.json>

Reads HEVY_ACCESS_TOKEN / HEVY_REFRESH_TOKEN from the environment (never
passed as CLI args, to keep them out of process listings/shell history).
<known_ids.json> is a JSON array of hevy_id strings already present in
fitness-log.json's sessions -- workouts matching one of these are skipped,
so re-running this doesn't re-append history that's already been pulled.

Prints one JSON object to stdout on success:
    {"hevy_auth": {"access_token", "refresh_token", "expires_at"},
     "new_sessions": [...]}

new_sessions is sorted oldest-first and already in fitness-log.json's
session shape (see fitness/CONTEXT.md).

On any failure -- refresh rejected, a fetch failing, a network error --
prints {"error": "<code or message>"} (plus "hevy_auth" if the refresh
itself succeeded before a later step failed) and exits 1. Never hangs:
every request has a fixed timeout. "InvalidRefreshToken" specifically
means the stored refresh token is dead and Hevy needs re-bootstrapping
(fitness/plans/01-hevy-integration.md Step 1), not a transient error.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://api.hevyapp.com"
TIMEOUT_SECONDS = 15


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

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("known_ids_file", help="Path to a JSON file: array of hevy_id strings already pulled")
    args = parser.parse_args()

    access_token = os.environ.get("HEVY_ACCESS_TOKEN")
    refresh_token = os.environ.get("HEVY_REFRESH_TOKEN")
    if not access_token or not refresh_token:
        print(json.dumps({"error": "HEVY_ACCESS_TOKEN/HEVY_REFRESH_TOKEN not set"}))
        return 1

    with open(args.known_ids_file, "r", encoding="utf-8") as f:
        known_ids = set(json.load(f))

    hevy_auth, error = refresh_tokens(access_token, refresh_token)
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
