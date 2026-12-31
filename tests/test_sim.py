"""The real hub, dwell tracker and report on the fake lawn."""

import cv2

from numbertwo.config import load_config
from numbertwo.hub import Hub
from numbertwo.report import save_report
from sim.lawn import BrownDetector, FakeCamera, position
from sim.run import SIM_CONFIG


def test_detector_finds_the_drawn_dog():
    camera, detector = FakeCamera(), BrownDetector()
    checked = 0
    while True:
        frame, t = camera.read()
        if t > 45:
            break
        real, found = position(camera.trip, t), detector.find(frame)
        if real and 30 < real[0] < 610:  # fully on camera
            assert abs(found[0] - real[0]) < 8 and abs(found[1] - real[1]) < 8
            checked += 1
        elif real is None:
            assert found is None
    assert checked > 200


def test_marks_the_stop_but_not_the_sniff(tmp_path):
    marked, pictures = [], []

    def save(frame, spots):
        marked.extend(spots)
        pictures.append(save_report(frame, spots, tmp_path))
        return pictures[-1]

    hub = Hub(load_config(SIM_CONFIG), open_camera=FakeCamera, detector=BrownDetector(),
              notify=lambda path, text: None, save=save)
    hub.handle("door")
    hub.handle("confirm")
    assert len(marked) == 1
    assert abs(marked[0].x - 301) < 10 and abs(marked[0].y - 211) < 10
    assert 16 < marked[0].seconds < 20
    assert cv2.imread(str(pictures[0])).shape == (360, 640, 3)
