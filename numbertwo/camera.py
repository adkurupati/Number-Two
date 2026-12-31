"""Any camera OpenCV can open: an rtsp/http stream, a webcam, or a video file."""

import os
import time

import cv2


class Camera:
    def __init__(self, source):
        source = str(source)
        self.is_file = os.path.isfile(source)
        self.cap = cv2.VideoCapture(int(source) if source.isdigit() else source)
        if not self.cap.isOpened():
            self.cap.release()
            raise ConnectionError("could not open the camera")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.start = time.monotonic()
        self.frames = 0

    def read(self):
        """Return (frame, seconds since start), or (None, None) when it ends."""
        ok, frame = self.cap.read()
        if not ok:
            return None, None
        self.frames += 1
        if self.is_file:  # files play faster than real life, so count frames instead
            return frame, self.frames / self.fps
        return frame, time.monotonic() - self.start

    def close(self):
        self.cap.release()
