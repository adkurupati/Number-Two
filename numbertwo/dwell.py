"""Finds the places he stood still long enough to count."""

import math
from dataclasses import dataclass

from .log import log


@dataclass
class Spot:
    x: float
    y: float
    seconds: float


class DwellTracker:
    def __init__(self, radius_px, min_s, max_s, lost_s):
        self.radius_px = radius_px
        self.min_s = min_s
        self.max_s = max_s
        self.lost_s = lost_s
        self.stop = []  # (t, x, y) for the place he's standing right now
        self.spots = []

    def _center(self):
        n = len(self.stop)
        return sum(p[1] for p in self.stop) / n, sum(p[2] for p in self.stop) / n

    def update(self, t, position):
        if position is None:
            if self.stop and t - self.stop[-1][0] > self.lost_s:
                self.finish()
            return
        if self.stop and math.dist(position, self._center()) > self.radius_px:
            self.finish()  # he moved
        self.stop.append((t, *position))

    def finish(self):
        """End the current stop and keep it if it was the right length."""
        if self.stop:
            seconds = self.stop[-1][0] - self.stop[0][0]
            if self.min_s <= seconds <= self.max_s:
                spot = Spot(*self._center(), seconds)
                self.spots.append(spot)
                log.info("spot at %.0f,%.0f for %.0fs", spot.x, spot.y, seconds)
        self.stop = []
