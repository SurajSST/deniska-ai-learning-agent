# Decisions

## 2026-11-09: Keep admin UI in FastAPI
Use a small same-origin console rather than adding an unnecessary frontend runtime.

## 2026-11-09: Keep provider secrets server-side
Provider keys must never be sent to the browser or compiled into microcontroller firmware.

## 2026-12-07: Return to ESP32-S3 + ESP32-CAM architecture
ESP32-S3 is the main controller for device-side audio, Wi-Fi, servo and peripheral management. ESP32-CAM is a separate live camera streamer. Raspberry Pi 4 and ESP8266 are set aside. The currently confirmed device hardware is INMP441, MAX98357A, ESP32-CAM, ESP32-S3, MG996R servo and a 3 W speaker.

The backend is responsible for speech recognition, assistant orchestration, AI provider calls and text-to-speech. The S3 captures and plays bounded audio; it does not run a large AI model locally.

## 2026-12-07: I²S audio and GPIO verification
INMP441 uses I²S input and MAX98357A uses I²S output. BCLK and WS may be shared for compatible full-duplex operation; microphone SD and amplifier DIN are separate data signals. Do not assign GPIO numbers until the exact YD-ESP-32 2022-V1.3 header pinout is visually confirmed. Keep audio tests modular and separate.

## 2026-12-07: Live-only camera operation
ESP32-CAM provides an on-demand/local live stream. Raw camera images and video are not stored by default; no continuous recording or unnecessary file transfer. Keep frame buffers in RAM and release them after streaming.

## 2026-12-07: Servo safety
MG996R stays disabled until its supply, GPIO and mechanical travel limits are verified. Use a separate regulated 5–6 V supply sized for actual peak/stall current, shared signal ground, mechanical stops and a manual cutoff. Reward actuation must be authenticated, bounded and idempotent.

## 2026-12-07: Cloud server from project start
The owner selected cloud hosting from the beginning (option B), not a PC-first or hybrid deployment. The active architecture is a cloud-hosted FastAPI backend; a local PC is only a development/test workstation and is not a runtime dependency.

The cloud backend owns authentication, device identity and authorization, AI provider routing, speech/vision orchestration, learning and quiz logic, progress, and device command authorization. AI credentials remain server-side. The hosting provider and deployment configuration are still to be selected after checking cost, supported long-lived streaming/WebSocket connections, region/latency, secrets, and operational limits.

ESP32-S3 and ESP32-CAM must initiate authenticated outbound TLS connections to the cloud because they may be behind school/home NAT. Do not require inbound port forwarding or expose device HTTP servers to the public internet. Use bounded audio messages and on-demand camera frames/stream sessions; no default raw-media retention or continuous recording.

## 2026-12-07: Preserve application software and deployment guardrails
Keep existing FastAPI, student/account, curriculum, quiz, progress, admin and provider foundations. All changes are restricted to GitHub development; main remains untouched. No deployment during implementation; deploy only after integration and explicit approval.

## 2026-12-07: Zero-cost cloud requirement
The owner requires Deniska to use cloud hosting and AI integrations at NPR 0 spend. Do not purchase hosting/API subscriptions, enable billing, add a payment method, accept chargeable trials, or allow pay-as-you-go/automatic paid fallback. Use only features verified to be available without payment details or billing activation. Enforce conservative request and media limits; stop integrations when free quotas are exhausted. If no genuinely free service supports a capability, disable or reduce that capability. Provider selection remains open until current no-card eligibility, quotas, region, WebSocket/streaming support, sleep/expiry behavior and data/privacy terms are verified. See `docs/ZERO_COST_CLOUD_ARCHITECTURE.md`.
