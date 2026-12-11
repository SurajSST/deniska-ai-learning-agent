# Deniska implementation roadmap

Last reconciled: 2026-12-10. Active hardware is ESP32-S3 + ESP32-CAM. Raspberry Pi 4 and ESP8266 are set aside.

## Product scope

- [x] Primary interaction through ESP32-S3 voice device, with PC Web App and Mobile PWA as companion interfaces.
- [x] Limit the learning product to Nepal Grade 11–12 (+2 Science).
- [x] Keep educational audio limited to curriculum-linked lessons, revision and original/licensed mnemonics; no general entertainment music.
- [x] Keep camera sessions explicitly requested and live/on-demand; no raw media archive by default.
- [x] Enforce NPR 0: no paid hosting/API, payment method, billing activation, chargeable trial or paid fallback.

## Existing foundations confirmed on development

- [x] FastAPI application includes curriculum, student learning, mission, device, camera and live-voice routes.
- [x] Curriculum API returns only fully ingested and reviewer-verified CDC Grade 11–12 material; unpublished/unverified content is withheld.
- [x] Voice provider registry, Gemini Live adapter, provider status endpoint and authenticated WebSocket route exist.
- [x] Live voice remains disabled unless the owner-approved no-card/no-billing eligibility gate and quota settings are configured.
- [x] ESP32-S3 Wi-Fi portal includes 2.4 GHz scan, credential storage, reconnect and BLE setup foundations.
- [x] ESP32-S3 firmware includes I2S microphone capture, speaker playback and WebSocket transport foundations.
- [x] PC Chat Board includes ESP32-S3 voice-session controls and provider readiness checks.

## Sprint 1 — Wi-Fi setup and device diagnostics

- [ ] Pull the latest development branch locally without dropping any saved stashes.
- [ ] Build ESP32-S3 firmware with PlatformIO; fix compile errors before any upload.
- [ ] Verify the setup AP starts when no saved SSID exists and that the portal is reachable at 192.168.4.1.
- [ ] Diagnose the reported “no 2.4 GHz networks found” condition using scan count, channel, RSSI and Wi-Fi mode logs; do not assume the router or board is faulty.
- [ ] Test scan refresh, secured/open network handling, connection success/failure and recovery AP behavior.
- [ ] Confirm heartbeat, RSSI and microphone/speaker/camera status in the signed-in device dashboard.
- [ ] Keep the locally stashed USB CDC setting and backup files intact; inspect before restoring any stash.

## Sprint 2 — Science Learning Engine

- [ ] Inspect and run the existing backend curriculum, assessment, quiz, mastery and mission tests.
- [ ] Verify CDC source register, ingestion completeness, coverage manifest and reviewer publication flow.
- [ ] Build the student-facing Grade 11/12 Science subject → chapter → lesson navigation using published verified nodes only.
- [ ] Add clear “content awaiting verification” states instead of fabricating official lessons when the verified catalogue is empty.
- [ ] Connect lesson explanations, page-cited source passages, practice questions, server-side scoring and topic mastery.
- [ ] Keep scope to Physics, Chemistry, Biology and Mathematics for the +2 Science pathway unless the verified CDC source requires another science subject.
- [ ] Ensure English LCD text remains supported; use Nepali/English language selection in web/mobile content where verified.

## Sprint 3 — AI voice assistance

- [ ] Compile and validate the existing INMP441 capture and MAX98357A playback code.
- [ ] Verify actual board pin labels and amplifier VIN/SD_MODE before powering or running speaker tests.
- [ ] Validate bounded PCM input/output, interruption, stop handling, reconnect and session timeout behavior.
- [ ] Run backend voice-route/provider tests and resolve lifecycle/quota edge cases.
- [ ] Verify a native speech-to-speech provider's no-card/no-billing terms, Nepal availability, quota, latency and data policy before enabling it.
- [ ] Keep provider credentials server-side; never put API keys in firmware or browser code.
- [ ] Keep live voice disabled and return a clear unavailable status until the zero-cost gate is explicitly approved.
- [ ] Verify Nepali and English conversational behavior only after the provider gate is passed.

## Sprint 4 — PC and Mobile integration

- [ ] Make PC Chat Board and Mobile PWA use the same signed-in student account, device ownership and conversation identity.
- [ ] Add Wi-Fi setup guidance, device diagnostics, voice controls, subject/lesson navigation and quiz progress to both interfaces.
- [ ] Add mobile controls for curriculum-only educational audio (play/pause/resume/stop) on the ESP32-S3 speaker.
- [ ] Use only original, public-domain or appropriately licensed audio assets.
- [ ] Verify responsive layouts, offline/unavailable states, CSRF/session protections and device ownership checks.

## ESP32-CAM live-only camera

- [x] Keep ESP32-CAM firmware separate from ESP32-S3 firmware.
- [ ] Build and test live stream/status endpoints on trusted Wi-Fi.
- [ ] Verify no SD/flash media writes and release every camera framebuffer.
- [ ] Add authenticated on-demand cloud relay only after hosting and privacy gates are verified.

## Verification and release guardrails

- [ ] Run backend tests: `python -m pytest -q -p no:cacheprovider`.
- [ ] Run frontend checks and ESP32-S3 PlatformIO build.
- [ ] Test microphone, speaker and camera independently before end-to-end integration.
- [ ] Review payload limits, authentication, quotas, privacy and zero-cost constraints.
- [ ] Do not deploy, enable billing, create paid resources, merge to main or flash hardware without explicit owner approval.
- All source changes stay on the existing GitHub `development` branch only; do not create another branch.
