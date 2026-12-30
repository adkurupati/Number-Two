// Number Two v1: back door node (Seeed XIAO ESP32S3 Sense)
//
// Deep sleeps until the reed switch says the back door opened. Then:
//   dark outside        -> has to be the dog, tell the hub right away
//   something moves     -> probably the dog, tell the hub
//   nothing for 60 s    -> back to sleep
// This does NOT recognize a dog yet, just darkness and motion.
//
// Reed switch between D1 (GPIO2) and GND, magnet on the door.
// Closed door = LOW, open door = HIGH.
//
// Arduino IDE: board XIAO_ESP32S3, PSRAM "OPI PSRAM", library PubSubClient.
// Copy secrets.example.h to secrets.h first.

#include <WiFi.h>
#include <PubSubClient.h>
#include "esp_camera.h"
#include "esp_sleep.h"
#include "driver/rtc_io.h"
#include "secrets.h"

// ---------- MQTT topics (must match main.py) ----------
const char* TOPIC_DOOR    = "home/backyard_door";
const char* TOPIC_DOG_OUT = "numbertwo/dog_out";
const char* TOPIC_STATUS  = "numbertwo/door_node/status";

// ---------- Door reed switch ----------
#define DOOR_PIN  2            // XIAO D1
#define DOOR_GPIO GPIO_NUM_2   // must be an RTC-capable pin to wake from deep sleep

// ---------- Tuning ----------
const uint32_t CHECK_WINDOW_MS   = 60000;  // how long to look for the dog after the door opens
const uint32_t FRAME_INTERVAL_MS = 200;    // ~5 checks per second
const float    MOTION_THRESHOLD  = 12.0f;  // average pixel change that counts as movement
const float    DARK_THRESHOLD    = 30.0f;  // average brightness (0-255) below this = dark out

// ---------- XIAO ESP32S3 Sense camera pins ----------
#define PWDN_GPIO_NUM  -1
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM  10
#define SIOD_GPIO_NUM  40
#define SIOC_GPIO_NUM  39
#define Y9_GPIO_NUM    48
#define Y8_GPIO_NUM    11
#define Y7_GPIO_NUM    12
#define Y6_GPIO_NUM    14
#define Y5_GPIO_NUM    16
#define Y4_GPIO_NUM    18
#define Y3_GPIO_NUM    17
#define Y2_GPIO_NUM    15
#define VSYNC_GPIO_NUM 38
#define HREF_GPIO_NUM  47
#define PCLK_GPIO_NUM  13

WiFiClient net;
PubSubClient mqtt(net);
uint8_t* prevFrame = nullptr;
size_t prevLen = 0;

// Survives deep sleep: counts wakes for the logs.
RTC_DATA_ATTR uint32_t wakeCount = 0;

// ---------- Door ----------
bool doorIsOpen() {
  // Read twice 30 ms apart so a bouncing contact doesn't count as a change.
  bool a = digitalRead(DOOR_PIN) == HIGH;
  delay(30);
  bool b = digitalRead(DOOR_PIN) == HIGH;
  return a && b;
}

// ---------- Camera ----------
bool startCamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;
  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = Y2_GPIO_NUM;  c.pin_d1 = Y3_GPIO_NUM;  c.pin_d2 = Y4_GPIO_NUM;  c.pin_d3 = Y5_GPIO_NUM;
  c.pin_d4 = Y6_GPIO_NUM;  c.pin_d5 = Y7_GPIO_NUM;  c.pin_d6 = Y8_GPIO_NUM;  c.pin_d7 = Y9_GPIO_NUM;
  c.pin_xclk = XCLK_GPIO_NUM;
  c.pin_pclk = PCLK_GPIO_NUM;
  c.pin_vsync = VSYNC_GPIO_NUM;
  c.pin_href = HREF_GPIO_NUM;
  c.pin_sccb_sda = SIOD_GPIO_NUM;
  c.pin_sccb_scl = SIOC_GPIO_NUM;
  c.pin_pwdn = PWDN_GPIO_NUM;
  c.pin_reset = RESET_GPIO_NUM;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_GRAYSCALE;  // small frames, all a tiny model needs
  c.frame_size = FRAMESIZE_QQVGA;        // 160x120
  c.fb_count = 1;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;
  if (esp_camera_init(&c) != ESP_OK) return false;
  // Throw away the first frames: auto exposure is still settling, which looks
  // like motion (and like darkness).
  for (int i = 0; i < 10; i++) {
    camera_fb_t* fb = esp_camera_fb_get();
    if (fb) esp_camera_fb_return(fb);
  }
  return true;
}

void stopCamera() {
  esp_camera_deinit();
  if (prevFrame) { free(prevFrame); prevFrame = nullptr; prevLen = 0; }
}

// ---------- Checks ----------
float brightness(camera_fb_t* fb) {
  uint32_t total = 0;
  for (size_t i = 0; i < fb->len; i++) total += fb->buf[i];
  return (float)total / fb->len;
}

// Average pixel change since the last frame.
float motionScore(camera_fb_t* fb) {
  if (!prevFrame || prevLen != fb->len) {
    if (prevFrame) free(prevFrame);
    prevFrame = (uint8_t*)ps_malloc(fb->len);
    prevLen = fb->len;
    memcpy(prevFrame, fb->buf, fb->len);
    return 0.0f;
  }
  uint32_t total = 0;
  for (size_t i = 0; i < fb->len; i++) {
    total += abs((int)fb->buf[i] - (int)prevFrame[i]);
  }
  memcpy(prevFrame, fb->buf, fb->len);
  return (float)total / fb->len;
}

// ---------- Door opened ----------
void handleDoorOpen() {
  uint32_t t0 = millis();
  bool camOk = startCamera();           // camera first: Wi-Fi takes a few seconds
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);

  bool doorPublished = false, seen = false, dogPublished = false;
  uint32_t wifiMs = 0, seenMs = 0;
  float seenLight = 0, seenMotion = 0;
  const char* why = "";

  while (millis() - t0 < CHECK_WINDOW_MS) {
    // Network side: connect when Wi-Fi comes up, then publish what we have.
    if (WiFi.status() == WL_CONNECTED) {
      if (!wifiMs) wifiMs = millis() - t0;
      if (!mqtt.connected()) mqtt.connect("numbertwo-door-node");
    }
    if (mqtt.connected()) {
      if (!doorPublished) {
        mqtt.publish(TOPIC_DOOR, "open");
        doorPublished = true;
      }
      if (seen && !dogPublished) {
        char msg[160];
        snprintf(msg, sizeof(msg),
                 "{\"why\":\"%s\",\"light\":%.1f,\"motion\":%.1f,\"seen_ms\":%lu,\"wifi_ms\":%lu,\"wake\":%lu}",
                 why, seenLight, seenMotion, (unsigned long)seenMs,
                 (unsigned long)wifiMs, (unsigned long)wakeCount);
        mqtt.publish(TOPIC_DOG_OUT, msg);
        Serial.printf("dog_out %s\n", msg);
        dogPublished = true;
        break;
      }
      mqtt.loop();
    }

    // Camera side: keep checking frames until something is seen.
    if (camOk && !seen) {
      camera_fb_t* fb = esp_camera_fb_get();
      if (fb) {
        float light = brightness(fb);
        float motion = motionScore(fb);
        esp_camera_fb_return(fb);
        Serial.printf("light %.1f motion %.1f\n", light, motion);  // for tuning
        if (light < DARK_THRESHOLD || motion > MOTION_THRESHOLD) {
          seen = true;
          why = light < DARK_THRESHOLD ? "dark" : "motion";
          seenMs = millis() - t0;
          seenLight = light;
          seenMotion = motion;
        }
      }
    }
    delay(FRAME_INTERVAL_MS);
  }

  if (mqtt.connected()) {
    mqtt.publish(TOPIC_STATUS, !camOk ? "camera_error" : (seen ? why : "nothing"));
    mqtt.loop();
    delay(100);
    mqtt.disconnect();
  }
  if (camOk) stopCamera();
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

// ---------- Sleep ----------
void goToSleep() {
  // Wake on the next change of the door. Door open now -> wake when it closes
  // (then sleep again waiting for the next open), so one long open door doesn't
  // keep re-waking the board.
  int wakeLevel = doorIsOpen() ? 0 : 1;
  rtc_gpio_pullup_en(DOOR_GPIO);
  rtc_gpio_pulldown_dis(DOOR_GPIO);
  esp_sleep_enable_ext0_wakeup(DOOR_GPIO, wakeLevel);
  Serial.printf("sleeping, wake when door %s\n", wakeLevel ? "opens" : "closes");
  Serial.flush();
  esp_deep_sleep_start();
}

// ---------- Main ----------
void setup() {
  Serial.begin(115200);
  rtc_gpio_deinit(DOOR_GPIO);  // hand the pin back from the sleep controller
  pinMode(DOOR_PIN, INPUT_PULLUP);
  wakeCount++;

  esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause();
  if (cause == ESP_SLEEP_WAKEUP_EXT0 && doorIsOpen()) {
    Serial.printf("wake %lu: door opened\n", (unsigned long)wakeCount);
    handleDoorOpen();
  }
  // Power-on, or woken by the door closing: nothing to do but sleep again.
  goToSleep();
}

void loop() {
  // Never reached: every wake runs setup() and ends in deep sleep.
}
