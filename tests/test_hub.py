"""Full trips with a fake camera and dog. Each test is one thing that can happen at the door."""

import pytest

from numbertwo.config import load_config
from numbertwo.hub import Hub


def normal_trip(t):
    """Walks out, stops for 15 s at (300, 200), wanders, gone at 40 s."""
    if t < 5:
        return 50 + t * 50, 200
    if t < 20:
        return 300, 200
    if t < 40:
        return 300 + (t - 20) * 15, 250
    return None


class House:
    def __init__(self, monkeypatch, only_dog=False, confirm="mqtt", dog=normal_trip):
        monkeypatch.setenv("WYZE_RTSP_URL", "fake")
        cfg = load_config()
        cfg["confirm"]["type"] = confirm
        self.now = 0
        self.dog = dog
        self.camera_works = True
        self.camera_starts = 0
        self.during = []  # (seconds into tracking, event)
        self.reports = []
        self.sent = []
        self.hub = Hub(cfg, open_camera=self.open_camera, detector=self,
                       notify=lambda path, text: self.sent.append(text),
                       only_dog=lambda settings: only_dog,
                       save=lambda frame, spots: self.reports.append(spots),
                       clock=lambda: self.now)

    def open_camera(self):
        self.camera_starts += 1
        if not self.camera_works:
            raise ConnectionError("no camera")
        self.t = 0
        return self

    def read(self):
        self.t += 0.1
        self.now += 0.1
        while self.during and self.t >= self.during[0][0]:
            self.hub.events.put(self.during.pop(0)[1])
        return "frame", self.t

    def close(self):
        pass

    def find(self, frame):
        return self.dog(self.t)

    def door(self, confirm=True):
        self.hub.handle("door")
        if confirm:
            self.now += 5
            self.hub.handle("confirm")


@pytest.fixture
def house(monkeypatch):
    return lambda **kw: House(monkeypatch, **kw)


def test_normal_trip(house):
    h = house()
    h.door()
    assert len(h.reports) == 1 and h.sent == ["1 spot(s) to check"]
    assert abs(h.reports[0][0].x - 300) < 5


def test_nothing_starts_without_confirmation(house):
    h = house()
    h.door(confirm=False)
    h.now += 91
    h.hub.handle("confirm")  # too late
    assert h.camera_starts == 0


def test_night_or_rain_skips_confirmation(house):
    h = house(only_dog=True)
    h.door(confirm=False)
    assert len(h.reports) == 1


def test_no_confirm_device(house):
    h = house(confirm="none")
    h.door(confirm=False)
    assert len(h.reports) == 1


def test_stray_confirm_does_not_get_around_the_cooldown(house):
    h = house(confirm="none")
    h.door()
    h.now += 30
    h.door()
    assert h.camera_starts == 1


def test_never_seen_means_no_report_and_no_cooldown(house):
    h = house(dog=lambda t: None)
    h.door()
    assert h.reports == [] and h.sent == []
    h.dog = normal_trip
    h.door()
    assert len(h.reports) == 1


def test_coming_back_in_is_ignored_then_next_trip_counts(house):
    h = house()
    h.door()
    h.now += 60
    h.door()
    assert h.camera_starts == 1
    h.now += 200
    h.door()
    assert h.camera_starts == 2


def test_door_during_a_trip_ends_it(house):
    h = house(dog=lambda t: (300, 200))
    h.during = [(30, "door"), (32, "confirm")]
    h.door()
    assert len(h.reports) == 1 and h.t < 31


def test_person_goes_first_then_the_dog(house):
    h = house(dog=lambda t: normal_trip(t - 70) if t > 70 else None)
    h.during = [(50, "door"), (52, "confirm")]
    h.door()
    assert h.camera_starts == 1 and len(h.reports) == 1


def test_broken_camera_does_not_crash_the_hub(house):
    h = house()
    h.camera_works = False
    h.door()
    h.camera_works = True
    h.door()
    assert len(h.reports) == 1
