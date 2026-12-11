# ESP32-CAM live streaming and on-demand vision

Status: local live-only firmware path is now the intended camera mode; physical sensor and pin mapping still require verification.

## Architecture

ESP32-CAM is a separate camera streamer. ESP32-S3 remains the main controller for I2S audio and servo. The camera board joins trusted Wi-Fi and serves a local MJPEG stream.

## Endpoints

- GET /status: reports camera server readiness and endpoint names.
- GET /stream: multipart MJPEG live stream.
- GET /capture: one JPEG frame when explicitly requested.

## Privacy behavior

- Camera frames remain in RAM; no SD or flash image/video storage.
- No automatic continuous frame upload to the backend.
- Framebuffers are returned after each response.
- Use no-store cache headers.
- Vision analysis occurs only after an explicit user request and uses a selected frame, not an always-on archive.

## Setup requirements

1. Confirm exact ESP32-CAM board revision and camera sensor marking.
2. Confirm a pin map for that exact PCB; do not guess from a generic ESP32-CAM example.
3. Configure local Wi-Fi credentials in ignored secrets.h.
4. Build and test /status and /stream on trusted Wi-Fi.
5. Restrict stream access to the trusted LAN during development; add authentication before remote exposure.

Do not save raw images or video by default. A live stream is not a recording feature.