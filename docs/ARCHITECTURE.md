# Deniska system architecture

Last updated: 2026-12-07.

## Active system decision

The active hardware architecture is **ESP32-S3 as the main device controller**, with a separate **ESP32-CAM for live camera streaming**. Raspberry Pi 4 and ESP8266 are set aside. Their old setup and test files are historical references, not active instructions.

The identified ESP32-S3 module is ESP32-S3-WROOM-1-N16R8 on a YD-ESP-32 2022-V1.3 carrier: 16 MB flash and 8 MB PSRAM were reported by chip identification. Exact carrier-board GPIO header mapping still needs visual verification.

The owner selected **cloud server from the start**, with a strict **NPR 0 total-cost requirement**. The runtime target is cloud-hosted; a PC is a development/test workstation only. A free preview stack is identified, but the backend, persistent-state migration, provider quotas and route wiring still need work. See `docs/ZERO_COST_CLOUD_ARCHITECTURE.md` and `docs/DEPLOYMENT_READINESS.md`.

## Hardware responsibilities

- **ESP32-S3:** main embedded controller, Wi-Fi provisioning, audio capture/playback, servo control, device status and outbound communication with the cloud backend.
- **INMP441:** digital I²S microphone input.
- **MAX98357A:** I²S digital audio amplifier.
- **3 W speaker:** connected to MAX98357A SPK+ / SPK− only.
- **ESP32-CAM:** separate camera module providing on-demand live camera frames/stream sessions through an outbound connection to the cloud. It does not control the audio or servo.
- **MG996R:** optional reward/dispenser actuator, disabled until its GPIO, supply and mechanical travel are verified.
- **Cloud backend:** authentication, device ownership/authorization, speech and vision orchestration, AI provider routing, text-to-speech, user/account services, curriculum, assessment/quiz scoring, progress, admin console and authorized device commands.

## Cloud connectivity model

Both boards may sit behind home or school Wi-Fi routers and NAT. Therefore, devices initiate outbound authenticated TLS connections to the cloud; the cloud must not depend on reaching a device's private LAN address.

- ESP32-S3 sends bounded audio chunks/requests and device telemetry through an authenticated HTTPS or secure WebSocket session. It receives bounded audio responses and authorized device commands.
- ESP32-CAM sends frames only for an explicitly requested vision interaction. A live session may use an authenticated outbound streaming connection if the selected hosting platform supports the required duration, throughput and backpressure. Do not expose the camera's local HTTP server publicly or require router port forwarding.
- The backend validates device identity, ownership, request size, rate limits and session authorization before accepting media or commands.
- Use TLS, per-device credentials that can be revoked/rotated, replay protection for commands, and short-lived session authorization. Never embed AI provider API keys in firmware.
- Keep audio and image buffers bounded in RAM. Do not record continuously, archive raw media, or retain raw frames/audio by default. Apply no-store cache headers to media responses and release buffers after use.

## Audio request flow

1. User deliberately activates voice capture.
2. INMP441 supplies digital audio to ESP32-S3 I²S RX.
3. S3 captures a bounded clip in RAM and sends it over an authenticated outbound TLS connection to the cloud backend.
4. Backend performs speech-to-text and routes the request to a local capability or configured AI provider.
5. Backend creates a bounded speech response using text-to-speech.
6. S3 receives audio and sends it through I²S TX to MAX98357A.
7. MAX98357A drives the 3 W speaker.

For low-latency conversational voice, evaluate a provider's server-side realtime API and secure WebSocket support. Keep provider-specific protocols behind a backend adapter so the device protocol remains stable. I²S BCLK and WS may be shared by microphone and amplifier for compatible full-duplex operation. INMP441 SD is an input to S3; MAX98357A DIN is a separate output from S3. The final GPIO numbers must be chosen from the exact carrier-board pinout, not guessed.

## Camera flow and privacy

ESP32-CAM does not rely on a cloud server pulling a private local IP. On an explicit user camera/vision request, the camera device initiates an authenticated outbound session and sends bounded frames to the cloud backend. The backend may forward selected frames to the configured vision model. Use backpressure and frame-rate/resolution limits appropriate to the board and hosting plan. Do not save raw frames, record video, or continuously upload frames by default.

## Backend and software boundaries

- Preserve and extend the existing FastAPI backend, private admin console, account/device ownership, curriculum, assessments, server-side quiz scoring, progress tracking and provider foundations.
- Firmware contains device control and bounded transport only; AI provider keys and user secrets remain on the backend.
- ESP32-S3 and ESP32-CAM have separate PlatformIO projects and separate local secret files.
- Hosting selection must first satisfy the zero-cost policy: no paid hosting/API, no payment method, no billing activation, no paid trial and no automatic paid fallback. Verify FastAPI compatibility, WebSockets/streaming, request duration, bandwidth, concurrency, regional latency to Nepal, quotas, data terms and sleep/expiry behavior on a truly free plan. Do not assume a static frontend host is sufficient for a realtime device backend.
- Select persistent database/object storage only where required; raw audio/video is not an archive use case. Keep persistent records limited to accounts, device metadata, consent/preferences, learning progress, quiz results and operational audit events.
- Hardware adapters must expose testable interfaces; compile and unit-test non-hardware logic before flashing.
- Provider/network failures must not cause unsafe servo movement or corrupt audio state.
- Quiz correctness and reward eligibility are determined by the backend assessment engine, never by an LLM or the microcontroller alone.

## Servo safety contract

The MG996R is a controlled dispenser actuator, not a free-running motor. Keep it disabled by default. Use a separate regulated 5–6 V supply sized from the actual servo peak/stall current, shared signal-reference ground, decoupling, bounded calibrated travel, mechanical stops and a manual power cutoff. Test with the linkage disconnected and no load before installing the mechanism. Reward commands must be authenticated, expiring and idempotent; one eligible attempt may trigger at most one dispense.

## Electrical safety

- INMP441: 3.3 V only; verify module pin labels.
- MAX98357A: use a regulated supply within the exact breakout rating; 5 V is the intended supply for the current setup. Share GND with S3.
- Speaker: connect across SPK+ and SPK− only. Do not connect either speaker wire to ground.
- Servo: never power from S3 3V3 or GPIO. Use separate regulated 5–6 V supply and common signal ground.
- Never assume all ESP32-S3 carrier boards expose the same pins. Confirm the exact board header and avoid reserved/boot-sensitive pins.
- Keep high-current servo wiring away from microphone and I²S signal wiring.

## Development and deployment

Work only on GitHub `development`; keep `main` unchanged. Build and test backend and both firmware projects locally, then perform staged hardware validation. Cloud deployment is the target architecture from the beginning, but do not deploy during implementation. Deploy only after integration, verification that every service remains NPR 0 without billing activation, and explicit approval. If a free plan cannot meet a requirement, disable or reduce that capability rather than paying.
