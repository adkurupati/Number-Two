"""Decides when to start the lawn camera and follows the dog.

door opens -> confirmed (or night/rain) -> track -> report -> cooldown

The hub doesn't know what kind of sensor, camera or detector it's using. Those
are passed in from main.py.
"""

import queue
import time

from .conditions import only_the_dog
from .dwell import DwellTracker
from .log import log
from .report import save_report


class Hub:
    def __init__(self, cfg, open_camera, detector, notify,
                 only_dog=only_the_dog, save=save_report, clock=time.monotonic):
        self.cfg = cfg
        self.open_camera = open_camera
        self.detector = detector
        self.notify = notify
        self.only_dog = only_dog
        self.save = save
        self.clock = clock
        self.events = queue.Queue()
        self.waiting_until = None  # door opened, waiting for the confirmation
        self.ignore_until = None   # just finished a trip

    # Called by the triggers, from their own threads.

    def door_opened(self):
        log.info("door opened")
        self.events.put("door")

    def confirmed(self):
        log.info("confirmed")
        self.events.put("confirm")

    def run(self):
        while True:
            self.handle(self.events.get())

    def handle(self, event):
        if self._should_track(event):
            self.waiting_until = None
            if self.track():
                self.ignore_until = self.clock() + self.cfg["tracking"]["cooldown_s"]

    def _should_track(self, event):
        now = self.clock()
        if event == "confirm":
            return self.waiting_until is not None and now < self.waiting_until
        if self.ignore_until is not None and now < self.ignore_until:
            log.info("ignoring door, just finished a trip")
            return False
        if self.cfg["confirm"]["type"] == "none" or self.only_dog(self.cfg["skip_confirm"]):
            return True
        self.waiting_until = now + self.cfg["confirm"]["timeout_s"]
        return False

    def track(self):
        """Follow the dog until he's gone. Returns True if he was ever seen."""
        log.info("starting camera")
        try:
            camera = self.open_camera()
        except ConnectionError as e:
            log.error("camera problem: %s", e)
            return False
        d = self.cfg["dwell"]
        dwell = DwellTracker(d["radius_px"], d["min_s"], d["max_s"], d["lost_s"])
        try:
            last_frame = self._follow(camera, dwell)
        finally:
            camera.close()
        dwell.finish()

        if last_frame is None:
            log.info("never saw him, no report")
            return False
        path = self.save(last_frame, dwell.spots)
        self.notify(path, f"{len(dwell.spots)} spot(s) to check")
        return True

    def _follow(self, camera, dwell):
        """Feed positions to dwell. Returns the last frame, or None if never seen."""
        limits = self.cfg["tracking"]
        every_n = self.cfg["detector"]["every_n_frames"]
        seen = False
        last_seen = 0
        last_frame = None
        n = 0
        while True:
            frame, t = camera.read()
            if frame is None:
                log.warning("camera stopped")
                break

            if self._door_opened_again():
                if seen and t > 10:
                    log.info("door opened again, he's coming in")
                    break
                if not seen:
                    last_seen = t  # maybe he's only coming out now, keep waiting

            n += 1
            if n % every_n:
                continue
            last_frame = frame
            position = self.detector.find(frame)
            dwell.update(t, position)
            if position:
                if not seen:
                    log.info("first saw him, %.1fs into the video", t)
                seen = True
                last_seen = t

            if t - last_seen > (limits["gone_s"] if seen else limits["show_up_s"]):
                break
            if t > limits["max_s"]:
                break
        return last_frame if seen else None

    def _door_opened_again(self):
        opened = False
        while not self.events.empty():
            opened = self.events.get() == "door" or opened
        return opened
