"""Log lines with milliseconds, so delays between steps can be read off them."""

import logging

log = logging.getLogger("numbertwo")


def setup_logging():
    logging.basicConfig(level=logging.INFO, datefmt="%H:%M:%S",
                        format="%(asctime)s.%(msecs)03d %(levelname)-7s %(message)s")
