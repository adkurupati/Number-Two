# Number Two

Finds where my dog went to the bathroom so I don't have to search the whole lawn.

A switch on the back door wakes an ESP32. If the ESP32 sees something move, or it's
dark out, it tells my laptop, which starts the lawn camera, follows the dog with YOLO,
and saves a picture with the spots circled.

![Lawn with one circled spot labeled 18s](docs/sim-report.jpg)

*From the sim. The circle is where the dog stood still for 18 seconds.*

## How it works

```
 back door                                laptop
┌──────────────────────┐   MQTT    ┌──────────────────────┐
│ reed switch          │   open    │ hub                  │
│   └─ wakes ESP32     │ ────────► │   └─ starts tracking │ ──► picture with
│        └─ camera:    │  dog_out  │        └─ YOLO       │     spots circled
│           dark or    │ ────────► │        └─ dwell time │
│           moving?    │           └──────────▲───────────┘
└──────────────────────┘                      │ video, only while tracking
                                         lawn camera
```

1. **The door opens.** The reed switch wakes the ESP32 from deep sleep and it sends `open`.
2. **The ESP32 takes a look.** It checks its camera for up to 60 seconds. If it's dark or
   something moves, it sends `dog_out`. If not, it goes back to sleep and the lawn camera
   never starts.
3. **The hub follows the dog.** Standing in one place for 8 to 90 seconds counts as a spot.
   Shorter is sniffing, longer is lying down.
4. **The trip ends** when he's been gone for 20 seconds or the door opens again. The hub
   saves the picture, then ignores the door for 3 minutes since that's him coming back in.

At night or in the rain nobody but the dog goes out, so the hub skips step 2. That's a guess
on purpose: if it was a person, the camera runs for about a minute, never sees a dog, and
nothing gets saved.

## Design decisions

- **Cheap checks first.** A switch costs nothing to leave on, a small camera costs a
  little, and YOLO on live video costs a lot. Each one only runs if the one before it says so.
- **Look for the dog standing still, not the poop.** Poop is tiny and hard to see in grass
  from a yard camera. A dog standing still is easy to measure, and it narrows the search to
  a few circles.
- **A switch instead of a Wi-Fi door sensor.** Wi-Fi is off in deep sleep, so a message
  can't wake the ESP32, but a pin can.
- **Camera before Wi-Fi.** Wi-Fi takes a few seconds to connect, and the dog doesn't wait.
  The ESP32 starts looking first and sends what it saw once it's online.
- **Only small messages leave the door.** The ESP32 never sends video.
- **The hub doesn't know what hardware it has.** Sensors, cameras and detectors are passed
  in, which is why the sim can run the same hub code.

## Run the sim

No hardware needed. It's the real hub, with a drawn lawn and a color detector in place of
the camera and YOLO.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m sim.run
```

Press Enter to let the dog out. He makes one 17 second stop and one 4 second sniff, and only
the stop should get circled. The picture goes in `reports/sim/`.

To include the messages between devices, install [Mosquitto](https://mosquitto.org) and use
three terminals:

```bash
mosquitto -c mosquitto.conf
python -m sim.run --mqtt
python -m sim.fake_door_node
```

Tests: `pip install pytest`, then `python -m pytest`

## Run it with hardware

Built for: a Seeed XIAO ESP32S3 Sense, a reed switch, a Wyze Cam v3 that gives an RTSP
link, and a MacBook.

**Door**

1. Wire the reed switch between D1 and GND. The magnet goes on the door, the switch on the frame.
2. In `door_node/`, copy `secrets.example.h` to `secrets.h` and fill in your Wi-Fi and the
   laptop's local IP address.
3. In the Arduino IDE, install the PubSubClient library, pick the board `XIAO_ESP32S3`, and
   set PSRAM to `OPI PSRAM`.
4. Upload `board_check` first. It prints brightness, motion and the switch, which is how you
   pick the two thresholds at the top of `door_node.ino`.
5. Upload `door_node`. If the board is asleep and won't upload, hold its B button while
   plugging it in.

**Laptop**

1. Run `pip install -r requirements-yolo.txt` in the same venv as the sim. This one is big,
   since YOLO needs PyTorch.
2. Copy `.env.example` to `.env` and add the camera link. Add your rough location if you want
   the rain check.
3. Run `mosquitto -c mosquitto.conf`. It has no password, so keep it on your home network.
4. Run `python main.py`. On a Mac, `caffeinate -i python main.py` keeps it from falling asleep.

The camera can't move once it's set up, because `radius_px` in `config.yaml` depends on the view.

### Using different devices

`config.yaml` is my setup. For yours, make a file with only what's different and run
`python main.py --config yours.yaml`.

| Part | Works with |
| --- | --- |
| Door | any sensor that sends MQTT, or anything that can make a web request |
| Second check | an MQTT message, or none |
| Lawn camera | any stream, webcam or video file OpenCV can open |
| Animal | anything YOLO already knows, like a cat |
| Alert | saved picture, plus Telegram if you want it |

`examples/` has a Zigbee door sensor, a web request, and a test that only needs a laptop webcam.

## License

[MIT](LICENSE)
