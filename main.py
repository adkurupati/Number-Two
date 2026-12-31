"""Run the hub.

    python main.py                                    # my setup (config.yaml)
    python main.py --config examples/webhook_door.yaml    # change only what's different
"""

import argparse

from numbertwo.camera import Camera
from numbertwo.config import load_config
from numbertwo.detector import YoloDetector
from numbertwo.hub import Hub
from numbertwo.log import log, setup_logging
from numbertwo.notify import make_notifier
from numbertwo.triggers import start_triggers


def main():
    parser = argparse.ArgumentParser(description="Number Two")
    parser.add_argument("--config", help="yaml file with your changes to config.yaml")
    args = parser.parse_args()

    setup_logging()
    cfg = load_config(args.config)
    hub = Hub(cfg,
              open_camera=lambda: Camera(cfg["camera"]["source"]),
              detector=YoloDetector(cfg["detector"]),
              notify=make_notifier(cfg["notify"]))
    start_triggers(cfg, hub)
    log.info("ready")
    try:
        hub.run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
