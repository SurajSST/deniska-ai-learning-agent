# Project status

Last reviewed: 2026-12-10.

## Active architecture

ESP32-S3 is the main controller and voice endpoint. ESP32-CAM is a separate on-demand, live-only camera device. INMP441 supplies I2S microphone input; MAX98357A drives the 3 W speaker; MG996R remains optional and disabled until its power and mechanical safety are verified. Raspberry Pi 4 and ESP8266 are legacy platforms and are being removed from the active build.

**Owner decision: cloud server from the beginning (option B).** The PC is only a development/test workstation. Owner requirement: **NPR 0 total cost**—no paid server/API, payment method, billing activation, chargeable trial or paid fallback. Cloud provider selection and no-card eligibility remain unverified. See docs/ZERO_COST_CLOUD_ARCHITECTURE.md.

## Live voice architecture

- Native speech-to-speech only for live conversation; no STT→LLM→TTS chain as the primary experience.
- FastAPI exposes provider status and an authenticated WebSocket live-audio route.
- Gemini Live is the first adapter; disabled by default until no-card/no-billing eligibility, quotas and privacy terms are verified.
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

- ESP32-S3 was detected on COM8 through an FTDI USB-Serial interface (VID:PID 0403:6001).
- `esptool` identified ESP32-S3 revision v0.2 with a 40 MHz crystal.
- Owner reports the INMP441 and MAX98357A wiring is now connected.
- Recorded wiring map: INMP441 SCK/WS/SD → GPIO 4/5/6; MAX98357A BCLK/LRC/DIN → GPIO 15/16/17. See docs/ESP32_S3_AUDIO_WIRING.md.
- Amplifier VIN rating and SD/enable default must be checked against the exact breakout before powering; the reported “RC” clock label should be verified as LRC/LRCLK/WS.
- Wiring completion is not yet an audio test result: microphone capture, speaker playback, and end-to-end voice have not been verified.

## Implementation status

- Backend native voice provider contract, Gemini Live adapter, provider status route, authenticated WebSocket route and conservative session limits added.
- Website `chat.html` provides the PC Chat Board and now reads the signed-in student's paired ESP32-S3 status, checks the live provider gate, and requests voice-session start/stop through the existing authenticated device session endpoint.
- Website homepage and project architecture pages now describe PC Chat Board + ESP32-S3 voice + separate ESP32-CAM.
- ESP32-S3 firmware contains bounded INMP441 I2S capture, MAX98357A I2S playback and authenticated WebSocket audio streaming code. This source has not yet been compiled or verified on the connected hardware.
- ESP32-CAM live-only stream still requires authenticated cloud relay validation.
- Free no-card/no-billing cloud hosting has not been selected or verified.

## Required next steps

1. Pull the latest `development` branch and compile ESP32-S3 firmware on the PC; COM8 is the currently detected serial port. Do not upload yet.
2. Review compile errors and correct them before hardware flashing.
3. Verify the exact MAX98357A breakout VIN rating and SD/enable state, then perform a supervised low-volume speaker test.
4. Run backend tests and static checks for the voice route/provider code.
5. Verify Gemini Live free-tier eligibility, no-card/no-billing access, quota and data-use terms; keep voice disabled until approved.
6. Pair the ESP32-S3 with the signed-in student account and verify heartbeat/session control from the Chat Board.
7. Verify live microphone-to-AI-to-speaker conversation only after provider and cloud hosting gates are approved.

## Branch and deployment safety

All changes target the existing GitHub development branch only. Do not create another branch, alter or merge main, deploy, enable billing, or flash hardware without explicit owner approval.
