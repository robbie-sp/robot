#!/usr/bin/env python3
"""Log in to Garmin Connect and pull run/ride activities + passive metrics.

Usage:
    python3 garmin_sync.py

Self-fetches its own inputs -- no CLI args, no GARMIN_AUTH_JSON env var.
Reads fitness-log.json directly from the Robot State Drive folder via
robot/scripts/drive_client.py (a direct, non-MCP Drive API read using
GOOGLE_SERVICE_ACCOUNT_JSON), extracts garmin_auth and the set of
garmin_id values already present in sessions itself -- mirrors
.claude/skills/fitness-hevy-sync/hevy_sync.py's self-fetch pattern.

Reads from the environment:
    GARMIN_EMAIL / GARMIN_PASSWORD -- used if fitness-log.json has no
                                       garmin_auth yet, or as garminconnect's
                                       own internal fallback if the stored
                                       session is rejected (it self-heals a
                                       poisoned token cache via a fresh
                                       credential login, no manual
                                       re-bootstrap needed -- unlike Hevy's
                                       refresh-token model).

Every activity is pulled into sessions -- including "strength_training"
("Train" on the watch, which Rob also logs in Hevy), since Garmin captures
useful data (heart rate, duration) Hevy doesn't. A later job is responsible
for merging same-session Hevy/Garmin pairs; this script doesn't dedupe
across sources, only within Garmin's own known_ids. Recognised
run/cycling/cardio/strength types are mapped to the friendly
"run"/"ride"/"cardio"/"strength" type names; anything else keeps Garmin's
own activityType.typeKey as-is (e.g. "walking", "hiking", "football").

Prints one JSON object to stdout on success:
    {"garmin_auth": "<tokenstore JSON string>",
     "new_activities": [...], "passive_metrics": [...]}
new_activities is sorted oldest-first, already in fitness-log.json's session
shape. passive_metrics is a single-entry list for today -- vo2max is only
included if a run in the pulled window had one attached (never fabricated);
resting_hr/sleep_score are included whenever the API returned them.

On any failure -- the Drive fetch itself, login rejected, a fetch failing,
a network error -- prints {"error": "<code>", "detail": "..."} (plus
"garmin_auth" if login/session refresh itself succeeded before a later step
failed) and exits 1. Never hangs -- garminconnect's client sets fixed
timeouts (10-30s) on every request. "DriveFetchFailed" means
fitness-log.json couldn't be read (check GOOGLE_SERVICE_ACCOUNT_JSON / the
service account's folder access). "GarminAuthRejected" specifically means
both the stored session AND the fallback credential login failed -- that
needs Rob's attention (dead/changed password), not a retry. Anything else
is transient (rate limiting, network).
"""

import json
import os
import sys
from datetime import date, timedelta

import garminconnect

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "robot", "scripts"))
import drive_client

ROBOT_STATE_FOLDER_ID = "1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv"
FITNESS_LOG_FILENAME = "fitness-log.json"

RUN_TYPES = {
    "running", "trail_running", "treadmill_running",
    "track_running", "street_running",
}
RIDE_TYPES = {
    "cycling", "road_biking", "mountain_biking",
    "indoor_cycling", "gravel_cycling", "virtual_ride",
}
CARDIO_TYPES = {
    "cardio", "indoor_cardio", "elliptical",
    "indoor_rowing", "stair_climbing", "hiit",
}
STRENGTH_TYPES = {
    "strength_training",  # Rob's "Train" activity type
}


def classify(type_key):
    if type_key in RUN_TYPES:
        return "run"
    if type_key in RIDE_TYPES:
        return "ride"
    if type_key in CARDIO_TYPES:
        return "cardio"
    if type_key in STRENGTH_TYPES:
        return "strength"
    return type_key or "other"


def transform(activity):
    type_key = activity.get("activityType", {}).get("typeKey", "")
    return {
        "date": activity["startTimeLocal"][:10],
        "type": classify(type_key),
        "source": "garmin",
        "garmin_id": activity["activityId"],
        "distance_km": round((activity.get("distance") or 0) / 1000, 2),
        "time_min": round((activity.get("duration") or 0) / 60, 1),
        "avg_hr": activity.get("averageHR"),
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
    stored_session = state.get("garmin_auth") or None
    known_ids = {s["garmin_id"] for s in state.get("sessions", []) if s.get("source") == "garmin"}

    email = os.environ.get("GARMIN_EMAIL")
    password = os.environ.get("GARMIN_PASSWORD")

    client = garminconnect.Garmin(email, password)
    try:
        client.login(tokenstore=stored_session)
    except garminconnect.GarminConnectAuthenticationError as e:
        print(json.dumps({"error": "GarminAuthRejected", "detail": str(e)}))
        return 1
    except Exception as e:
        print(json.dumps({"error": type(e).__name__, "detail": str(e)}))
        return 1

    garmin_auth = client.client.dumps()

    today = date.today()
    week_ago = today - timedelta(days=7)

    try:
        activities = client.get_activities_by_date(
            week_ago.isoformat(), today.isoformat()
        )
        stats = client.get_stats(today.isoformat())
        sleep = client.get_sleep_data(today.isoformat())
    except Exception as e:
        print(json.dumps(
            {"error": type(e).__name__, "detail": str(e), "garmin_auth": garmin_auth}
        ))
        return 1

    new_activities = []
    latest_vo2max = None
    for activity in sorted(activities, key=lambda a: a.get("startTimeLocal", "")):
        if activity.get("vO2MaxValue"):
            latest_vo2max = activity["vO2MaxValue"]
        entry = transform(activity)
        if entry["garmin_id"] in known_ids:
            continue
        new_activities.append(entry)

    metrics = {}
    resting_hr = stats.get("restingHeartRate")
    if resting_hr is not None:
        metrics["resting_hr"] = resting_hr
    sleep_scores = (sleep.get("dailySleepDTO") or {}).get("sleepScores") or {}
    sleep_score = sleep_scores.get("overall", {}).get("value")
    if sleep_score is not None:
        metrics["sleep_score"] = sleep_score
    if latest_vo2max is not None:
        metrics["vo2max"] = latest_vo2max

    passive_metrics = [{"date": today.isoformat(), **metrics}] if metrics else []

    print(json.dumps({
        "garmin_auth": garmin_auth,
        "new_activities": new_activities,
        "passive_metrics": passive_metrics,
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
