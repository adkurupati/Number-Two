"""Everything that can tell the hub something happened.

To add a new kind, write a function that takes (settings, hub), calls
hub.door_opened() when the door opens, and add it to TRIGGERS.
"""

import hmac
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paho.mqtt.client as mqtt

from .adapters import DoorAdapter
from .log import log


class MqttListener:
    """One broker connection shared by every mqtt trigger."""

    def __init__(self, host, port):
        self.host, self.port = host, port
        self.handlers = []  # (topic, function)
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="numbertwo-hub")
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def listen(self, topic, handler):
        self.handlers.append((topic, handler))

    def start(self):
        if not self.handlers:
            return
        try:
            self.client.connect(self.host, self.port)
        except OSError as e:
            raise SystemExit(f"can't reach the MQTT broker at {self.host}:{self.port} ({e})")
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        log.info("mqtt: %s", reason_code)
        for topic, _ in self.handlers:
            client.subscribe(topic)

    def _on_message(self, client, userdata, msg):
        for topic, handler in self.handlers:
            if mqtt.topic_matches_sub(topic, msg.topic):
                handler(msg)


def mqtt_door(settings, hub, listener):
    adapter = DoorAdapter(settings.get("open_values", ["open"]),
                          settings.get("closed_values", ["closed"]),
                          settings.get("json_key"))

    def on_message(msg):
        opened = adapter.just_opened(msg.payload)
        # A retained message is the broker repeating old news when we connect.
        if opened and not msg.retain:
            hub.door_opened()

    listener.listen(settings["topic"], on_message)


def webhook_door(settings, hub):
    """POST /door with the header "X-Token: <WEBHOOK_TOKEN from .env>"."""
    token = os.environ.get("WEBHOOK_TOKEN")
    if not token:
        raise SystemExit("the webhook trigger needs WEBHOOK_TOKEN in .env")

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            sent = self.headers.get("X-Token", "")
            if self.path != "/door":
                self.send_response(404)
            elif not hmac.compare_digest(sent.encode(), token.encode()):
                self.send_response(403)
            else:
                hub.door_opened()
                self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer((settings.get("host", "0.0.0.0"), settings.get("port", 8080)), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log.info("webhook: listening on port %d", server.server_port)
    return server


def keyboard_door(settings, hub):
    def wait_for_enter():
        for _ in sys.stdin:
            hub.door_opened()

    log.info("keyboard: press Enter to open the door")
    threading.Thread(target=wait_for_enter, daemon=True).start()


TRIGGERS = {"webhook": webhook_door, "keyboard": keyboard_door}


def start_triggers(cfg, hub):
    listener = MqttListener(cfg["mqtt"]["host"], cfg["mqtt"]["port"])
    for settings in cfg["triggers"]:
        kind = settings["type"]
        if kind == "mqtt":
            mqtt_door(settings, hub, listener)
        elif kind in TRIGGERS:
            TRIGGERS[kind](settings, hub)
        else:
            raise SystemExit(f"config: unknown trigger '{kind}'")

    if cfg["confirm"]["type"] == "mqtt":
        listener.listen(cfg["confirm"]["topic"], lambda msg: msg.retain or hub.confirmed())
    listener.start()
