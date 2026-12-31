"""Saves the lawn picture with each spot circled."""

import os
from datetime import datetime

import cv2

from .log import log


def save_report(frame, spots, folder="reports"):
    os.makedirs(folder, exist_ok=True)
    frame = frame.copy()
    for spot in spots:
        x, y = int(spot.x), int(spot.y)
        cv2.circle(frame, (x, y), 30, (0, 0, 255), 3)
        cv2.putText(frame, f"{spot.seconds:.0f}s", (x + 34, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    path = os.path.join(folder, datetime.now().strftime("%Y%m%d-%H%M%S.jpg"))
    cv2.imwrite(path, frame)
    log.info("saved %s with %d spot(s)", path, len(spots))
    return path
