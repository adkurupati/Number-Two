// Bench test for the door board. No Wi-Fi, no sleeping.
// Prints brightness, motion and the reed switch once a second (115200 baud).
// Also how I pick DARK_THRESHOLD and MOTION_THRESHOLD for door_node.

#include "esp_camera.h"

#define DOOR_PIN 2  // XIAO D1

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

uint8_t* prevFrame = nullptr;
size_t prevLen = 0;
bool camOk = false;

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

void setup() {
  Serial.begin(115200);
  pinMode(DOOR_PIN, INPUT_PULLUP);
  delay(2000);
  camOk = startCamera();
}

void loop() {
  Serial.printf("psram %s | camera %s | door %s", psramFound() ? "ok" : "MISSING",
                camOk ? "ok" : "FAILED", digitalRead(DOOR_PIN) == HIGH ? "open" : "closed");
  if (camOk) {
    camera_fb_t* fb = esp_camera_fb_get();
    if (fb) {
      float light = brightness(fb);
      float motion = motionScore(fb);
      Serial.printf(" | light %.1f | motion %.1f", light, motion);
      esp_camera_fb_return(fb);
    } else {
      Serial.print(" | no frame");
    }
  }
  Serial.println();
  delay(1000);
}
