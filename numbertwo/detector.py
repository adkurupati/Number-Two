"""Finds the animal in a frame. Anything with find(frame) -> (x, y) or None works."""


class YoloDetector:
    def __init__(self, settings):
        try:
            from ultralytics import YOLO  # big install, the sim and tests don't need it
        except ImportError:
            raise SystemExit("YOLO isn't installed, run: pip install -r requirements-yolo.txt")

        self.model = YOLO(settings["model"])
        self.confidence = settings["confidence"]
        ids = [i for i, name in self.model.names.items() if name == settings["animal"]]
        if not ids:
            raise SystemExit(f"config: {settings['model']} doesn't know what a "
                             f"'{settings['animal']}' is")
        self.classes = ids

    def find(self, frame):
        """Center of the biggest match, or None."""
        boxes = self.model.predict(frame, classes=self.classes, conf=self.confidence,
                                   verbose=False)[0].boxes
        corners = [box.xyxy[0].tolist() for box in boxes]
        if not corners:
            return None
        x1, y1, x2, y2 = max(corners, key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))
        return (x1 + x2) / 2, (y1 + y2) / 2
