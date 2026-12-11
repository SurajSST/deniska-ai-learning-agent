# Deniska AI Learning Companion

Deniska is a compact, multilingual AI assistant with voice and camera interaction. Learning support for Nepal +2 / Grades 11–12 is an important use case, but the assistant is not limited to quizzes or student-only tasks.

## Active hardware architecture

- **Main controller:** ESP32-S3 development board (YD-ESP-32 2022-V1.3, ESP32-S3-WROOM-1-N16R8; 16 MB flash and 8 MB PSRAM reported by chip identification).
- **Microphone:** INMP441 digital I²S microphone.
- **Speaker amplifier:** MAX98357A I²S amplifier.
- **Speaker:** 3 W speaker connected only to the amplifier's SPK+ and SPK− outputs.
- **Camera:** separate ESP32-CAM board for on-demand live camera sessions. It sends frames to the cloud only when a user explicitly requests a vision interaction.
- **Actuator:** MG996R servo for the optional reward/dispenser mechanism.
- **AI/backend:** cloud-hosted FastAPI backend handles authentication, device authorization, speech/vision orchestration, AI-provider calls, learning services and text-to-speech. A PC is a development workstation only, not a required runtime server.

Raspberry Pi 4 and ESP8266 are set aside and are not part of the active build. Their historical setup notes remain archived for reference only.

## Audio signal flow

1. INMP441 captures audio digitally and sends it to ESP32-S3 through I²S RX.
2. ESP32-S3 sends bounded audio clips through an authenticated outbound TLS connection to the cloud backend.
3. The backend performs speech-to-text, assistant processing and text-to-speech using configured services.
4. ESP32-S3 receives generated audio and sends it through I²S TX to MAX98357A.
5. MAX98357A drives the 3 W speaker.

The microphone and amplifier may share I²S BCLK and WS clocks when configured for compatible full-duplex operation. Microphone SD is an ESP32-S3 input; amplifier DIN is a separate ESP32-S3 output. GPIO numbers remain unassigned until the exact board header/pinout is checked.

## Camera signal flow and privacy

ESP32-CAM initiates an authenticated outbound connection to the cloud when the user requests a camera/vision action. The cloud must not try to pull a private LAN IP or require router port forwarding. Use bounded frames, backpressure and short-lived sessions. Raw frames/audio are not stored by default; no continuous recording or automatic media archive is part of the design.

## Power and electrical safety

- INMP441 uses 3.3 V logic/power; do not feed it 5 V.
- MAX98357A VIN must follow the actual module rating (normally a regulated 5 V supply for this build). Join signal ground with ESP32-S3 ground.
- Connect the speaker only across SPK+ and SPK−. Neither speaker terminal goes to GND; the amplifier output is bridge-tied.
- Do not power the MG996R from the ESP32-S3 3V3 pin or GPIO. Use a separate regulated 5–6 V supply sized for the actual servo's peak/stall current and connect supply ground to ESP32-S3 ground for signal reference.
- Do not choose or connect GPIO pins until the exact ESP32-S3 board header layout is confirmed. Avoid boot-strapping, USB, flash and PSRAM-reserved pins.
- Test microphone, amplifier/speaker, camera and servo separately before integrating them.

## Software architecture

- Preserve the existing FastAPI backend, accounts, curriculum, assessments, quiz scoring, progress, admin console and tests.
- Keep the ESP32-S3 firmware modular: provisioning/network, I²S audio, servo safety, and device status.
- Keep ESP32-CAM firmware separate from ESP32-S3 firmware.
- Both devices initiate authenticated outbound TLS connections to the cloud; do not expose local device HTTP servers publicly.
- AI-provider credentials stay on the backend; never compile them into firmware.
- Capture audio/video only for explicit interactions. Do not retain raw media by default.
- Gemini may be configured as the preferred provider when valid API access is available. Other providers remain optional; do not assume API use is free.
- Enforce the zero-cost policy: no paid hosting, paid API, billing activation, payment method, paid trial or automatic paid fallback. Use only verified no-card free allowances; stop integrations at safe quota limits. See `docs/ZERO_COST_CLOUD_ARCHITECTURE.md`.
- Hosting for FastAPI, WebSockets/streaming, request duration and latency to Nepal must be selected only after verifying that the required features are genuinely free without billing activation. The cloud provider is not yet selected.

## Development workflow

All source and documentation changes are made on the GitHub `development` branch only. Keep `main` unchanged. Run automated tests and local PlatformIO builds before hardware flashing. Cloud hosting is the target from the beginning, but do not deploy during implementation; deployment requires integration, cost review and explicit approval.

## Run backend locally for development (PowerShell)

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r backend\requirements.txt
    python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8010

## Tests

    python -m pytest -q -p no:cacheprovider

See `docs/ZERO_COST_CLOUD_ARCHITECTURE.md`, `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_ROADMAP.md`, `docs/PROJECT_STATUS.md`, `docs/DENISKA_HARDWARE_WIRING_PLAN.md`, `docs/VOICE_PIPELINE_DESIGN.md`, and `docs/ESP32_S3_HARDWARE_VALIDATION.md`.
