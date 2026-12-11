# Deniska Technical Blueprint

## Product mission

Build Deniska as a compact, low-cost, multilingual AI assistant that can understand spoken requests, respond through a speaker, and use a camera when requested. Learning support for Nepal +2 / Grades 11–12 is a core application, not the only purpose.

## Active hardware architecture

- ESP32-S3 development board is the main embedded controller.
- INMP441 is the digital I²S microphone.
- MAX98357A is the I²S audio amplifier.
- 3 W speaker connects only to MAX98357A SPK+ and SPK−.
- ESP32-CAM is a separate board for live camera streaming.
- MG996R servo is an optional reward/dispenser actuator.
- PC/backend handles STT, AI orchestration/provider calls and TTS.

Raspberry Pi 4 and ESP8266 are set aside from the active build.

## Signal flows

**Voice input:** INMP441 -> I²S RX -> ESP32-S3 -> bounded authenticated audio request -> backend speech-to-text -> assistant orchestration.

**Voice output:** backend text-to-speech -> bounded audio response -> ESP32-S3 -> I²S TX -> MAX98357A -> 3 W speaker.

**Vision:** ESP32-CAM -> local live MJPEG stream -> user-requested frame analysis. No raw image/video storage by default.

**Reward:** backend assessment result -> authenticated, expiring, idempotent reward entitlement -> S3 safety checks -> bounded MG996R movement.

## Hardware constraints

- INMP441 requires 3.3 V and I²S input.
- MAX98357A uses I²S output and a regulated supply within the breakout rating; 5 V is planned for the current module.
- The speaker connects only across SPK+ / SPK−; neither terminal is ground.
- MG996R requires a separate regulated 5–6 V supply sized from its actual peak/stall current. Share ground only as a signal reference; add decoupling and mechanical stops.
- Exact ESP32-S3 GPIOs are not assigned until the carrier-board pinout is verified. Do not copy pin numbers from generic ESP32-S3 examples.
- Keep servo supply noise away from the I²S microphone path.

## Software principles

- Preserve the existing FastAPI backend, accounts, curriculum, assessments, quiz scoring, progress, admin and tests.
- Keep S3 firmware modular: provisioning, I²S audio input/output, servo safety, device status and transport.
- Keep ESP32-CAM firmware independent from the S3 firmware.
- AI-provider credentials remain on the backend; no AI key is embedded in device firmware.
- Capture audio only after deliberate activation; bound clip duration and size.
- Camera is live/on-demand; do not record or retain raw media by default.
- Keep local device status and safe hardware tests functional if cloud AI is unavailable.
- Do not allow an LLM or browser to decide physical servo movement without a validated backend entitlement.

## Development sequence

1. Reconcile all project documentation and active firmware notes.
2. Confirm exact S3 and camera board pinouts.
3. Build separate INMP441 capture and MAX98357A playback tests.
4. Validate ESP32-CAM local MJPEG stream.
5. Verify servo power and bounded motion without a mechanical load.
6. Integrate backend audio transport, STT, assistant orchestration and TTS.
7. Integrate camera frame analysis only on explicit request.
8. Complete hardware, privacy, security and reliability tests.
9. Deploy only after explicit approval.

## Branch and release policy

All implementation occurs on GitHub development. Keep main untouched. No Vercel/cloud deployment during hardware integration.
