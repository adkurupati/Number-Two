"""Where the picture goes after it's saved. A notifier is a function(path, text)."""

import os

import requests


def telegram(path, text):
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    try:
        with open(path, "rb") as photo:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto",
                              data={"chat_id": chat, "caption": text},
                              files={"photo": photo}, timeout=20)
        if not r.ok:
            print("telegram failed:", r.status_code)
    except requests.RequestException as e:
        # Only the type: the full message has the bot token in it.
        print("telegram failed:", type(e).__name__)


def make_notifier(settings):
    if settings["type"] == "none":
        return lambda path, text: None
    if settings["type"] == "telegram":
        for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
            if not os.environ.get(name):
                raise SystemExit(f"telegram needs {name} in .env")
        return telegram
    raise SystemExit(f"config: unknown notify type '{settings['type']}'")
