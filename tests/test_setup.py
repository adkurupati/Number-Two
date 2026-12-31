"""Config files, conditions and the triggers themselves."""

import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from numbertwo.conditions import is_night
from numbertwo.config import load_config
from numbertwo.triggers import MqttListener, mqtt_door, webhook_door

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.yaml"))


class FakeHub:
    def __init__(self):
        self.opens = 0

    def door_opened(self):
        self.opens += 1


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_examples_load(path, monkeypatch):
    monkeypatch.setenv("WYZE_RTSP_URL", "fake")
    cfg = load_config(path)
    assert cfg["confirm"]["type"] == "none"
    assert cfg["dwell"]["min_s"] == 8  # everything else is kept


def test_typo_in_config_is_caught(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("dwell:\n  min_seconds: 3\n")
    with pytest.raises(SystemExit, match="dwell.min_seconds"):
        load_config(bad)


def test_night():
    at = lambda hour: datetime(2026, 1, 1, hour)
    assert is_night([22, 6], at(23)) and is_night([22, 6], at(5))
    assert not is_night([22, 6], at(6)) and not is_night([22, 6], at(12))
    assert is_night([1, 5], at(3)) and not is_night([1, 5], at(23))
    assert not is_night(None, at(23))


def test_mqtt_ignores_retained_messages():
    hub, listener = FakeHub(), MqttListener("unused", 1883)
    mqtt_door({"topic": "door"}, hub, listener)
    message = lambda retain: SimpleNamespace(topic="door", payload=b"open", retain=retain)
    listener._on_message(None, None, message(True))
    assert hub.opens == 0
    listener._on_message(None, None, message(False))
    assert hub.opens == 1


def test_webhook_needs_the_token(monkeypatch):
    monkeypatch.setenv("WEBHOOK_TOKEN", "right")
    hub = FakeHub()
    server = webhook_door({"host": "127.0.0.1", "port": 0}, hub)

    def post(path, token):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}",
                                         method="POST", headers={"X-Token": token})
        try:
            return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request).status
        except urllib.error.HTTPError as e:
            return e.code

    assert post("/door", "wrong") == 403
    assert post("/other", "right") == 404
    assert hub.opens == 0
    assert post("/door", "right") == 204
    assert hub.opens == 1
    server.shutdown()
