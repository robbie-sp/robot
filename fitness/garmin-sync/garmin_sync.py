#!/usr/bin/env python3
"""Log in to Garmin Connect and pull run/ride activities + passive metrics.

Usage:
    python3 garmin_sync.py <known_ids.json>

Reads from the environment (never CLI args):
    GARMIN_AUTH_JSON               -- stored session tokenstore JSON string
                                       (the "garmin_auth" field from
                                       fitness-log.json). Tried first, so a
                                       normal run never touches the password.
    GARMIN_EMAIL / GARMIN_PASSWORD -- used if GARMIN_AUTH_JSON is absent, or
                                       as garminconnect's own internal
                                       fallback if the stored session is
                                       rejected (it self-heals a poisoned
                                       token cache via a fresh credential
                                       login, no manual re-bootstrap needed --
                                       unlike Hevy's refresh-token model).

<known_ids.json> is a JSON array of garmin_id values already present in
fitness-log.json's sessions -- activities matching one of these are skipped.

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

On any failure -- login rejected, a fetch failing, a network error -- prints
{"error": "<code>", "detail": "..."} (plus "garmin_auth" if login/session
refresh itself succeeded before a later step failed) and exits 1. Never
hangs -- garminconnect's client sets fixed timeouts (10-30s) on every
request. "GarminAuthRejected" specifically means both the stored session AND
the fallback credential login failed -- that needs Rob's attention (dead/
changed password), not a retry. Anything else is transient (rate limiting,
network).
"""

import argparse
import json
import os
import sys
from datetime import date, timedelta

import garminconnect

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

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "known_ids_file",
        help="Path to a JSON file: array of garmin_id values already pulled",
    )
    args = parser.parse_args()

    with open(args.known_ids_file, "r", encoding="utf-8") as f:
        known_ids = set(json.load(f))

    stored_session = os.environ.get("GARMIN_AUTH_JSON") or None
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
