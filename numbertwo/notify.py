"""Where the picture goes after it's saved. A notifier is a function(path, text)."""

import os

import requests

from .log import log


def telegram(path, text):
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    try:
        with open(path, "rb") as photo:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto",
                              data={"chat_id": chat, "caption": text},
                              files={"photo": photo}, timeout=20)
        if not r.ok:
            log.warning("telegram failed: %s", r.status_code)
    except requests.RequestException as e:
        # Only the type: the full message has the bot token in it.
        log.warning("telegram failed: %s", type(e).__name__)


def make_notifier(settings):
    if settings["type"] == "none":
        return lambda path, text: None
    if settings["type"] == "telegram":
        for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
            if not os.environ.get(name):
                raise SystemExit(f"telegram needs {name} in .env")
        return telegram
    raise SystemExit(f"config: unknown notify type '{settings['type']}'")
