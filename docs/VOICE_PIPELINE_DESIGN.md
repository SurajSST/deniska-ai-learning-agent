# Deniska native live voice architecture

Status: ESP32-S3 audio firmware and its native-audio WebSocket foundation exist. The S3/CAM wiring is documented, but the S3 COM port, physical I2S path, server connection and end-to-end conversation are not verified. No student-suitable zero-cost live voice provider is currently approved.

## Required user experience

Deniska must behave like a live mobile voice conversation: continuous listening while the session is active, natural spoken replies, barge-in/interruption, and no requirement to type or use a separate speech-to-text/text-to-speech pipeline.

## Audio path

1. INMP441 captures mono PCM16 audio over I2S RX on ESP32-S3.
2. ESP32-S3 streams bounded PCM chunks to the authenticated cloud WebSocket.
3. FastAPI forwards audio to the selected native speech-to-speech provider.
4. Provider audio responses stream back as PCM16.
5. ESP32-S3 buffers a small bounded amount and plays audio through I2S TX / MAX98357A.
6. Interruption events flush the device playback buffer immediately.

The Gemini adapter is disabled and cannot be activated for this student-facing service under the current Gemini API age terms. OpenAI Realtime is metered and conflicts with the NPR 0 budget. A replacement must be suitable for a school-learning service, work within a hard no-billing limit, meet audio privacy requirements, support English and Nepali, and provide bidirectional low-latency audio. No current candidate meets that full set of requirements. See [live voice provider review](LIVE_VOICE_READINESS.md).

## Wire format and limits

- Device input: PCM signed 16-bit little-endian, mono, 16 kHz.
- Provider output: PCM signed 16-bit little-endian, mono, 24 kHz.
- Device sends binary WebSocket frames; JSON control messages include {"type":"stop"}.
- Audio chunks are capped at 8192 bytes and must be 16-bit aligned.
- Session duration and daily usage are bounded by server settings.
- The current in-memory limiter is single-process only; replace it with shared storage before multi-worker deployment.

## Current ESP32-S3 wiring record

See [ESP32-S3 audio hardware wiring](ESP32_S3_AUDIO_WIRING.md) for the complete wiring and safety checklist.

- INMP441 I2S RX: SCK=GPIO4, WS=GPIO5, SD=GPIO6; VDD=3V3; GND=common GND.
- MAX98357A I2S TX: BCLK=GPIO15, LRC/LRCLK/WS=GPIO16, DIN=GPIO17; GND=common GND.
- MAX98357A VIN must stay within the exact breakout's rated input range; use 5 V only if its documentation permits it.
- MAX98357A SD is an enable/shutdown control, not an I2S signal. Confirm its breakout default and drive the documented enable level before playback if required.
- GAIN is left at the module's documented default unless deliberately configured.
- Speaker connects only between SPK+ and SPK-; neither output terminal connects to ground.
- The final clock pin was reported verbally as “RC”; verify the module's silkscreen is LRC/LRCLK/WS before treating the pin assignment as final.
- The owner reports wiring connected; no successful microphone capture or speaker playback test has yet been recorded.

## Security and zero-cost policy

- Device authentication uses X-Device-Token in the WebSocket handshake.
- Provider credentials stay server-side and never enter ESP firmware.
- Live voice is disabled by default; Gemini is blocked in code.
- Do not enable a provider until the owner verifies no-card/no-billing access, free quota, latency from Nepal, data-use terms, and student privacy requirements.
- No paid fallback, billing activation, automatic upgrades, or surprise charges.
- No raw audio recording or persistent audio storage. Media is transient and processed only during an explicitly started session.

## Implementation status

- Added provider contract, disabled-provider status, authenticated device WebSocket route, session cap, and conservative in-memory daily limiter.
- ESP32-S3 firmware contains the microphone/speaker WebSocket client and the startup greeting. Preserve the greeting data header and local device settings when updating firmware.
- ESP32-CAM is configured to receive Wi-Fi and paired server details from the S3 over UART, then upload one transient JPEG per second only after an authenticated camera-start command. Compile and verify the updated firmware before flashing.
- Remote camera start/stop and signed-in live-view controls are available in the device page. Physical camera, microphone, speaker and server round-trip still require end-to-end verification.
