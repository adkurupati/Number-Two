"""Stands in for the ESP32 and reed switch. Sends the same messages as door_node.ino.

    python -m sim.fake_door_node
"""

import json
import time

import paho.mqtt.client as mqtt

from numbertwo.config import load_config

from .run import SIM_CONFIG


def main():
    cfg = load_config(SIM_CONFIG)
    door_topic, dog_topic = cfg["triggers"][0]["topic"], cfg["confirm"]["topic"]
    host, port = cfg["mqtt"]["host"], cfg["mqtt"]["port"]

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fake-door-node")
    try:
        client.connect(host, port)
    except OSError as e:
        raise SystemExit(f"can't reach the MQTT broker at {host}:{port} ({e})")
    client.loop_start()

    print("Enter = door opens and something moves")
    print("n     = door opens but nothing moves")
    print("q     = quit")
    wakes = 0
    try:
        while True:
            key = input("> ").strip().lower()
            if key == "q":
                break
            wakes += 1
            client.publish(door_topic, "open")
            print("sent: open")
            if key == "n":
                continue
            time.sleep(1)
            client.publish(dog_topic, json.dumps({
                "why": "motion", "light": 120.0, "motion": 20.0,
                "seen_ms": 1000, "wifi_ms": 800, "wake": wakes}))
            print("sent: something moved")
    except (EOFError, KeyboardInterrupt):
        pass
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    main()
