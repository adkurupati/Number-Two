"""Stands in for the lawn camera and YOLO.

The camera draws a brown dog walking the path in trip.yaml. The detector really
looks for him in the picture (by color), so it isn't just told the answer.
"""

import time
from pathlib import Path

import cv2
import numpy as np
import yaml

TRIP = Path(__file__).parent / "trip.yaml"
WIDTH, HEIGHT, FPS = 640, 360, 10
BROWN = (40, 70, 110)  # blue, green, red


def position(trip, t):
    """Where the dog is at time t, or None when he's not on camera."""
    for (t1, x1, y1), (t2, x2, y2) in zip(trip, trip[1:]):
        if t1 <= t < t2:
            part = (t - t1) / (t2 - t1)
            return x1 + part * (x2 - x1), y1 + part * (y2 - y1)
    return None


def draw_lawn():
    noise = np.random.default_rng(1).integers(-12, 12, (HEIGHT, WIDTH, 1))
    lawn = np.clip(np.array([60, 140, 70]) + noise, 0, 255).astype(np.uint8)
    cv2.rectangle(lawn, (0, 0), (WIDTH, 60), (200, 200, 200), -1)  # fence
    for x in range(0, WIDTH, 40):
        cv2.line(lawn, (x, 0), (x, 60), (150, 150, 150), 2)
    return lawn


class FakeCamera:
    """Same read() and close() as numbertwo.camera.Camera."""

    def __init__(self, trip_file=TRIP, speed=None):
        self.trip = yaml.safe_load(Path(trip_file).read_text())
        self.speed = speed  # None means as fast as possible
        self.lawn = draw_lawn()
        self.frames = 0

    def read(self):
        self.frames += 1
        if self.speed:
            time.sleep(1 / FPS / self.speed)
        t = self.frames / FPS
        frame = self.lawn.copy()
        dog = position(self.trip, t)
        if dog:
            x, y = int(dog[0]), int(dog[1])
            cv2.ellipse(frame, (x, y), (18, 10), 0, 0, 360, BROWN, -1)
            cv2.circle(frame, (x + 18, y - 8), 7, BROWN, -1)
        return frame, t

    def close(self):
        pass


class BrownDetector:
    """Same find() as numbertwo.detector.YoloDetector."""

    def find(self, frame):
        color = np.array(BROWN)
        match = cv2.inRange(frame, color - 10, color + 10)
        if cv2.countNonZero(match) < 50:
            return None
        ys, xs = np.nonzero(match)
        return float(xs.mean()), float(ys.mean())
