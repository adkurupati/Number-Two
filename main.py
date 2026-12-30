# Number Two v1
# finds where my dog went to the bathroom so i don't have to search the whole lawn
#
# reed switch on back door -> wakes the esp32 -> esp32 tells this script over mqtt
# -> this pulls the wyze stream, follows the dog with yolo, saves a picture with
# the spots circled
#
# everything is hardcoded to my house. runs on my macbook:
#   mosquitto -c mosquitto.conf
#   caffeinate -i python main.py

import math
import os
import queue
import time
from datetime import datetime

import cv2
import paho.mqtt.client as mqtt
import requests
from dotenv import load_dotenv
from ultralytics import YOLO

load_dotenv()
WYZE_URL = os.environ["WYZE_RTSP_URL"]
LAT = os.environ.get("HOME_LAT")  # only used to ask if it's raining
LON = os.environ.get("HOME_LON")

events = queue.Queue()
model = YOLO("yolov8n.pt")


def on_connect(client, userdata, flags, reason_code, properties):
    print("mqtt connected")
    client.subscribe("home/backyard_door")
    client.subscribe("numbertwo/dog_out")


def on_message(client, userdata, msg):
    text = msg.payload.decode(errors="ignore")
    print(datetime.now().strftime("%H:%M:%S"), msg.topic, text)
    if msg.topic == "home/backyard_door" and text == "open":
        events.put("door")
    elif msg.topic == "numbertwo/dog_out":
        events.put("dog")


def is_night():
    hour = datetime.now().hour
    return hour >= 22 or hour < 6


def is_raining():
    if not LAT or not LON:
        return False
    try:
        r = requests.get("https://api.open-meteo.com/v1/forecast",
                         params={"latitude": LAT, "longitude": LON, "current": "precipitation"},
                         timeout=3)
        return r.json()["current"]["precipitation"] > 0
    except Exception as e:
        print("weather check failed, assuming no rain:", e)
        return False


def find_dog(frame):
    # class 16 is dog in the dataset yolo comes trained on
    boxes = model.predict(frame, classes=[16], conf=0.4, verbose=False)[0].boxes
    best = None
    best_area = 0
    for box in boxes:
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        area = (x2 - x1) * (y2 - y1)
        if area > best_area:
            best_area = area
            best = ((x1 + x2) / 2, (y1 + y2) / 2)
    return best


def check_stop(stop, spots):
    # 8 to 90 seconds in one place = bathroom. shorter is sniffing, longer is lying down
    if not stop:
        return
    seconds = stop[-1][0] - stop[0][0]
    if 8 <= seconds <= 90:
        x = sum(p[1] for p in stop) / len(stop)
        y = sum(p[2] for p in stop) / len(stop)
        spots.append((x, y, seconds))
        print(f"spot at {x:.0f},{y:.0f} for {seconds:.0f}s")


def save_report(frame, spots):
    os.makedirs("reports", exist_ok=True)
    frame = frame.copy()
    for x, y, seconds in spots:
        cv2.circle(frame, (int(x), int(y)), 30, (0, 0, 255), 3)
        cv2.putText(frame, f"{seconds:.0f}s", (int(x) + 34, int(y)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    path = datetime.now().strftime("reports/%Y%m%d-%H%M%S.jpg")
    cv2.imwrite(path, frame)
    print("saved", path, "with", len(spots), "spots")


def track():
    """Follow the dog until he's gone. Returns True if he was ever seen."""
    print("starting wyze stream")
    cap = cv2.VideoCapture(WYZE_URL)
    if not cap.isOpened():
        print("COULD NOT OPEN WYZE STREAM")
        return False

    start = time.time()
    last_seen = start
    seen = False
    last_frame = None
    stop = []   # (time, x, y) for the place he's standing right now
    spots = []  # places he stood long enough
    n = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            print("stream died")
            break
        now = time.time()

        while not events.empty():
            event = events.get()
            if event == "door" and seen and now - start > 10:
                print("door opened again, he's coming in")
                cap.release()
                check_stop(stop, spots)
                save_report(last_frame, spots)
                return True
            if not seen:
                last_seen = now  # maybe he's only coming out now, keep waiting

        n += 1
        if n % 3 != 0:  # yolo on every frame can't keep up
            continue
        last_frame = frame

        dog = find_dog(frame)
        if dog:
            seen = True
            last_seen = now
            x, y = dog
            if stop:
                cx = sum(p[1] for p in stop) / len(stop)
                cy = sum(p[2] for p in stop) / len(stop)
                if math.dist((x, y), (cx, cy)) > 40:  # he moved
                    check_stop(stop, spots)
                    stop = []
            stop.append((now, x, y))
        elif stop and now - stop[-1][0] > 2:  # lost him
            check_stop(stop, spots)
            stop = []

        # give him a minute to show up, but only 20s once he's been seen and left
        if now - last_seen > (20 if seen else 60):
            break
        if now - start > 900:
            break

    cap.release()
    check_stop(stop, spots)
    if seen:
        save_report(last_frame, spots)
    else:
        print("never saw him, no report")
    return seen


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="numbertwo-hub")
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect("localhost", 1883)
    client.loop_start()

    waiting_until = 0   # door opened in the daytime, waiting for the esp32 to see him
    ignore_until = 0    # just finished a trip, next door open is him coming in

    print("ready")
    while True:
        event = events.get()
        now = time.time()
        go = False

        if event == "door":
            if now < ignore_until:
                print("ignoring door, just finished a trip")
                continue
            # nobody but the dog goes out at night or in the rain
            if is_night() or is_raining():
                print("night or rain, has to be the dog")
                go = True
            else:
                waiting_until = now + 90
        elif event == "dog" and now < waiting_until:
            go = True

        if go:
            waiting_until = 0
            if track():
                ignore_until = time.time() + 180


if __name__ == "__main__":
    main()
