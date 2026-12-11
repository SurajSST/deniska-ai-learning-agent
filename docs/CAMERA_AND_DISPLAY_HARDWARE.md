# Deniska camera hardware record

Last updated: 2026-12-07.

## Active camera

ESP32-CAM is a separate camera board dedicated to local live MJPEG streaming over trusted Wi-Fi. ESP32-S3 remains the main audio and servo controller. The exact ESP32-CAM PCB revision, sensor marking and camera pin map must be confirmed before flashing.

## Live-only behavior

- /status reports camera server readiness.
- /stream serves MJPEG frames.
- /capture returns one JPEG only when explicitly requested.
- Frames stay in RAM and framebuffers are returned after sending.
- Do not save images or video to SD or flash.
- Do not automatically upload or continuously archive frames.
- Use no-store cache headers and restrict the stream to a trusted LAN during development.

ESP32-CAM is a separate Wi-Fi board; it is not wired to the S3 camera GPIO. Vision analysis is requested through the application/backend only when the user asks.

## Board verification

Confirm the exact camera sensor and camera GPIO map for this board. Do not assume all ESP32-CAM boards share the same pinout. Verify stable regulated power and serial programmer wiring before firmware upload.

Older Pi LCD and display notes are historical and are not part of the current confirmed hardware inventory.