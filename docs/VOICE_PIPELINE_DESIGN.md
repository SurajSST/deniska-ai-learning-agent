# Deniska native live voice architecture

Status: backend implementation foundation added; ESP32-S3 audio wiring has been reported connected and documented, but physical I2S operation, provider eligibility, and end-to-end device streaming are not yet verified.

## Required user experience

Deniska must behave like a live mobile voice conversation: continuous listening while the session is active, natural spoken replies, barge-in/interruption, and no requirement to type or use a separate speech-to-text/text-to-speech pipeline.

## Audio path

1. INMP441 captures mono PCM16 audio over I2S RX on ESP32-S3.
2. ESP32-S3 streams bounded PCM chunks to the authenticated cloud WebSocket.
3. FastAPI forwards audio to the selected native speech-to-speech provider.
4. Provider audio responses stream back as PCM16.
5. ESP32-S3 buffers a small bounded amount and plays audio through I2S TX / MAX98357A.
6. Interruption events flush the device playback buffer immediately.

Gemini Live is the first provider adapter. Additional providers must implement the same LiveVoiceProvider / LiveVoiceSession contract and must genuinely support native audio-in/audio-out. Text-only, STT-only, and separate TTS pipelines are not eligible for this live provider list.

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
- DENISKA_LIVE_VOICE_ENABLED=false by default.
- Do not enable a provider until the owner verifies no-card/no-billing access, free quota, latency from Nepal, data-use terms, and student privacy requirements.
- No paid fallback, billing activation, automatic upgrades, or surprise charges.
- No raw audio recording or persistent audio storage. Media is transient and processed only during an explicitly started session.

## Implementation status

- Added provider contract, Gemini Live adapter, provider status endpoint, authenticated WebSocket route, session cap, and conservative in-memory daily limiter.
- Hardware wiring has been documented; ESP32-S3 firmware still needs I2S capture/playback and WebSocket client implementation.
- Compile and test firmware before any upload. Do not flash hardware or deploy until the device protocol is implemented, tests/builds pass, and the owner explicitly approves the action.
