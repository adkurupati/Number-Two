"""The real hub on a fake lawn.

    python -m sim.run           # press Enter to let the dog out, no setup needed
    python -m sim.run --mqtt    # door events over MQTT, like the real thing
"""

import argparse
import time
from pathlib import Path

from numbertwo.config import load_config
from numbertwo.hub import Hub
from numbertwo.log import log, setup_logging
from numbertwo.report import save_report
from numbertwo.triggers import start_triggers

from .lawn import BrownDetector, FakeCamera

SIM_CONFIG = Path(__file__).parent / "sim.yaml"


def main():
    parser = argparse.ArgumentParser(description="Number Two on a fake lawn")
    parser.add_argument("--mqtt", action="store_true",
                        help="use a broker and sim.fake_door_node instead of the Enter key")
    parser.add_argument("--speed", type=float, default=4, help="4 = four times faster than real life")
    args = parser.parse_args()
    if args.speed <= 0:
        parser.error("--speed has to be more than 0")

    setup_logging()
    cfg = load_config(SIM_CONFIG)
    if not args.mqtt:
        cfg["triggers"] = [{"type": "keyboard"}]
        cfg["confirm"]["type"] = "none"

    hub = Hub(cfg,
              open_camera=lambda: FakeCamera(speed=args.speed),
              detector=BrownDetector(),
              notify=lambda path, text: log.info(text),
              save=lambda frame, spots: save_report(frame, spots, "reports/sim"),
              clock=lambda: time.monotonic() * args.speed)
    start_triggers(cfg, hub)
    log.info("ready")
    try:
        hub.run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
