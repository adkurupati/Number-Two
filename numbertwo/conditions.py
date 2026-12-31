"""Times when only the dog would be going outside."""

import os
from datetime import datetime

import requests

from .log import log


def is_night(hours, now=None):
    if not hours:
        return False
    start, end = hours
    hour = (now or datetime.now()).hour
    if start > end:  # goes past midnight
        return hour >= start or hour < end
    return start <= hour < end


def is_raining():
    lat, lon = os.environ.get("HOME_LAT"), os.environ.get("HOME_LON")
    if not lat or not lon:
        return False
    try:
        r = requests.get("https://api.open-meteo.com/v1/forecast",
                         params={"latitude": lat, "longitude": lon, "current": "precipitation"},
                         timeout=3)
        return r.json()["current"]["precipitation"] > 0
    except (requests.RequestException, ValueError, KeyError, TypeError) as e:
        # Only the type: the full message has the home location in it.
        log.warning("weather check failed, assuming no rain: %s", type(e).__name__)
        return False


def only_the_dog(settings):
    return is_night(settings["night"]) or (settings["rain"] and is_raining())
