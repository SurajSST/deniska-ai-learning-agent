# Deniska hardware inventory and reward mechanism

Last updated: 2026-12-07. This document distinguishes owner-confirmed parts from interfaces that have not yet been electrically verified.

## Product purpose

Deniska is a compact, multilingual AI assistant with voice and camera interaction. Learning, quiz and reward features are applications of the assistant, not its only purpose.

## Current owner-confirmed hardware

| Component | Role | Verification still required |
|---|---|---|
| ESP32-S3 development board | Main controller | Exact carrier header pinout and USB mode |
| ESP32-CAM | Separate live camera streamer | Exact PCB revision, sensor and camera pin map |
| INMP441 | Digital I2S microphone | Breakout labels and I2S wiring |
| MAX98357A | I2S speaker amplifier | Breakout supply rating and pin labels |
| 3 W speaker | Audio output | Impedance/condition and amplifier compatibility |
| MG996R servo | Optional reward/dispenser actuator | Servo rating, separate supply and safe mechanical travel |

## System responsibilities

- ESP32-S3: I2S audio input/output, Wi-Fi/device communication and controlled servo operation.
- ESP32-CAM: live MJPEG streaming; it does not control audio or servo.
- PC/backend: STT, assistant orchestration, AI provider calls, TTS, accounts, learning/quiz scoring and reward authorization.
- AI-provider keys and account secrets remain on the backend, never in firmware.

## Electrical requirements

- INMP441 is digital I2S and uses 3.3 V. Do not connect VDD to 5 V or use analogRead for this microphone.
- MAX98357A uses I2S and a regulated supply within its actual breakout rating; 5 V is planned. Share ground with S3.
- INMP441 SD is an S3 input; MAX98357A DIN is a separate S3 output. BCLK and WS may be shared if compatible full-duplex I2S is configured.
- The speaker connects only across MAX98357A SPK+ and SPK-. Neither terminal is ground.
- MG996R requires a separate regulated 5-6 V supply sized from actual peak/stall current. Join grounds for signal reference; never power it from S3 3V3 or GPIO.
- GPIO assignments remain pending until the exact ESP32-S3 carrier pinout is visually confirmed. Avoid USB, flash, PSRAM-reserved and boot-sensitive pins.
- Keep servo supply wiring away from microphone/I2S signals as much as practical.

## Reward mechanism transaction

1. Assessment engine scores the completed attempt on the backend.
2. A qualifying result creates one unique, expiring reward entitlement.
3. Backend sends one authenticated, idempotent command.
4. ESP32-S3 checks command validity, cooldown and mechanism-ready state.
5. Servo executes one calibrated, mechanically bounded movement.
6. Device reports acknowledged, failed or uncertain outcome; do not claim physical dispensing without verification.

Keep servo disabled until power, GPIO, mechanical stops and manual cutoff are verified. Test with the linkage disconnected and a dummy object first. A jam or uncertain state must stop automatic retries.

## Power

Use regulated supplies within each module rating. Do not connect raw battery or solar voltage directly to any board. Keep S3 and audio supplies stable; servo uses a separate high-current regulated branch. Join grounds only for signal reference and use suitable wiring, protection and decoupling.

## Integration order

1. Verify S3 and ESP32-CAM pinouts.
2. Verify microphone and amplifier pin labels/supply ratings.
3. Test INMP441 capture alone.
4. Test MAX98357A and speaker output alone at low volume.
5. Verify full-duplex I2S operation.
6. Test ESP32-CAM live stream without image/video storage.
7. Verify servo supply and bounded movement without load.
8. Integrate backend voice, vision and reward contracts.