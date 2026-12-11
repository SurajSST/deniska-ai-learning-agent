# Project status

Last reviewed: 2026-12-11.

## Active architecture

ESP32-S3 is the main controller and voice endpoint. ESP32-CAM is a separate on-demand, live-only camera device. INMP441 supplies I2S microphone input; MAX98357A drives the 3 W speaker; MG996R remains optional and disabled until its power and mechanical safety are verified. Raspberry Pi 4 and ESP8266 are legacy platforms and are being removed from the active build.

**Owner decision: cloud server from the beginning (option B).** The PC is only a development/test workstation. Owner requirement: **NPR 0 total cost**—no paid server/API, payment method, billing activation, chargeable trial or paid fallback. Cloud provider selection and no-card eligibility remain unverified. See docs/ZERO_COST_CLOUD_ARCHITECTURE.md.

## Live voice architecture

- Native speech-to-speech only for live conversation; no STT→LLM→TTS chain as the primary experience.
- FastAPI exposes provider status and an authenticated WebSocket live-audio route.
- Gemini Live is blocked for this student-facing service under current Gemini API age terms. No eligible zero-cost live voice provider is configured.
- OpenAI Realtime is recorded as a future interface option but disabled because paid usage conflicts with NPR 0.
- Session audio: device input PCM16 mono 16 kHz; provider output PCM16 mono 24 kHz.
- Current server limiter is in-memory and single-process; shared quota storage is required before multi-worker use.

## Owner-confirmed hardware inventory

- ESP32-S3 development board (YD-ESP-32 2022-V1.3 / ESP32-S3-WROOM-1-N16R8 reported).
- ESP32-CAM board.
- INMP441 I2S microphone.
- MAX98357A I2S amplifier.
- 3 W speaker.
- MG996R servo motor (disabled pending independent verification).

## ESP32-S3 audio wiring status

- The current PC check identified the ESP32-S3 on COM8 (FTDI) and the ESP32-CAM on COM3 (CH340). Read-only chip checks confirmed ESP32-S3 revision v0.2 and ESP32-D0WD-V3 respectively.
- Earlier board applications were installed on their matching ports with upload hashes verified. This update's S3/CAM builds compile, but have not been installed because COM3 did not respond. No NVS erase occurred. The startup greeting header is byte-for-byte restored to the approved version, and the audio archive and local hardware settings are unchanged.
- Owner reports the INMP441 and MAX98357A wiring is now connected.
- Recorded wiring map: INMP441 SCK/WS/SD → GPIO 4/5/6; MAX98357A BCLK/LRC/DIN → GPIO 15/16/17. See docs/ESP32_S3_AUDIO_WIRING.md.
- Amplifier VIN rating and SD/enable default must be checked against the exact breakout before powering; the reported “RC” clock label should be verified as LRC/LRCLK/WS.
- Wiring completion is not yet an audio test result: microphone capture, speaker playback, and end-to-end voice have not been verified.
- Owner reports the S3 UART wires use GPIO1/GPIO2 and the ESP32-CAM uses U0R/U0T. Firmware now maps S3 GPIO1 TX → CAM U0R/GPIO3 RX and S3 GPIO2 RX ← CAM U0T/GPIO1 TX at 115200 baud. The CAM U0R/U0T share COM3's USB-UART adapter, so its data cable must be disconnected during live UART operation while the separate camera supply stays connected. UART and camera Wi-Fi have not yet been runtime-verified. S3 Wi-Fi is saved and connected, but the S3 NVS has no paired server device ID, so authenticated server operations also require pairing.

## Implementation status

- Backend native voice WebSocket foundation and conservative session limits added. Gemini Live is hard-disabled for this student-facing service.
- Website `chat.html` provides the PC Chat Board and now reads the signed-in student's paired ESP32-S3 status, checks the live provider gate, and requests voice-session start/stop through the existing authenticated device session endpoint.
- Website homepage and project architecture pages now describe PC Chat Board + ESP32-S3 voice + separate ESP32-CAM.
- ESP32-S3 firmware contains bounded INMP441 I2S capture, MAX98357A I2S playback, startup greeting audio and authenticated WebSocket streaming. Preserve the existing greeting data and local settings.
- ESP32-S3 sends saved Wi-Fi details and paired server identity to the ESP32-CAM over UART before the startup greeting plays. The unchanged greeting playback is blocking at boot; the UART status probe can distinguish a link failure from missing Wi-Fi setup.
- ESP32-CAM HTTPS upload, transient server relay, and signed-in student start/stop/view controls are implemented and compiled. Actual UART reception, server reachability, device pairing, and cloud relay remain unverified.
- Wi-Fi setup remains available from the S3's protected local setup network and phone browser without a PC data cable. Runtime camera controls are exposed in the student frontend. A secure remote firmware updater is not implemented; firmware code changes still require a USB upload.
- Free no-card/no-billing cloud hosting has not been selected or verified.

## Required next steps

1. Verify the physical S3-to-CAM crossed TX/RX wiring and common ground against `firmware/README.md`; COM3 did not report receiving the S3 UART message.
2. Pair the S3 to the signed-in student account through the encrypted BLE setup flow; do not expose or manually copy its device token.
3. Confirm the configured API base URL points to a live backend before testing heartbeat or frame uploads.
4. Verify the exact MAX98357A breakout VIN rating and SD/enable state, then perform a supervised low-volume speaker test.
5. Select a student-suitable, no-billing provider before enabling voice. The requested Google APIs do not form a safe, durable NPR 0 stack; see [live voice readiness](LIVE_VOICE_READINESS.md).
6. Validate the authenticated path end to end: student frontend → server command → S3 → CAM UART → transient server frame → signed-in live view.

## Branch and deployment safety

All source changes target the existing GitHub development branch. The user has requested deployment and hardware setup; deploy only after a valid host and student-suitable AI provider are confirmed. Never erase flash or alter the existing greeting audio/settings during firmware work.
