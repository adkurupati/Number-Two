"""Turns whatever a door sensor sends into "open" or "closed".

Every sensor words it differently: open, ON, {"contact": false}... The words are
set per trigger in the config, so a new sensor doesn't need new code.
"""

import json


class DoorAdapter:
    def __init__(self, open_values=("open",), closed_values=("closed",), json_key=None):
        self.open_values = {str(v).lower() for v in open_values}
        self.closed_values = {str(v).lower() for v in closed_values}
        self.json_key = json_key
        self.last = None
        self.reports_closed = False

    def read(self, payload):
        """Return "open", "closed", or None for anything else (offline, battery level...)."""
        text = payload.decode(errors="ignore").strip()
        if self.json_key:
            try:
                value = json.loads(text)
                for key in self.json_key.split("."):
                    value = value[key]
            except (ValueError, KeyError, TypeError):
                return None
            text = str(value)
        if text.lower() in self.open_values:
            return "open"
        if text.lower() in self.closed_values:
            return "closed"
        return None

    def just_opened(self, payload):
        """True only when the door goes from closed to open.

        Some sensors repeat "open" the whole time the door is open. My ESP32 only
        ever sends "open", so until a "closed" shows up every "open" counts.
        """
        state = self.read(payload)
        if state is None:
            return False
        repeat = state == self.last and self.reports_closed
        self.last = state
        if state == "closed":
            self.reports_closed = True
        return state == "open" and not repeat
