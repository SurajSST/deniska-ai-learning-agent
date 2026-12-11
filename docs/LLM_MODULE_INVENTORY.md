# Native voice and AI provider inventory

Last reviewed: 2026-12-08.

## Product rule

Deniska's primary conversational interface is native speech-to-speech. A provider qualifies for the live voice router only if it supports bidirectional streaming audio input and audio output in one live session, including interruption/turn-taking. STT-only, chat-completion-only, and separate TTS pipelines are not live voice providers.

## Native live voice providers

| Provider | Capability | Project status |
|---|---|---|
| Gemini Live | Native real-time audio input/output | First adapter implemented; disabled until owner verifies NPR 0/no-card/no-billing eligibility and privacy terms |
| OpenAI Realtime | Native real-time audio input/output | Listed as a future interface option but disabled because paid usage conflicts with NPR 0 |
| Future providers | Must meet the same native audio contract | Add through the LiveVoiceProvider contract; never silently activate |

## Existing text AI

The existing text provider registry remains available for non-live backend tasks. It is not used to fake live voice by chaining STT and TTS. Provider credentials remain server-side.

## Zero-cost controls

- Default live voice state is disabled.
- Session maximum defaults to 120 seconds.
- Local daily voice budget defaults to 300 seconds.
- Only explicitly enabled, configured providers may connect.
- No paid fallback or billing activation.
- The in-memory limiter is a development guard only; use shared storage before multi-worker deployment.

## Active hardware boundary

ESP32-S3 is the primary controller with INMP441 I2S microphone and MAX98357A I2S amplifier. ESP32-CAM is a separate on-demand live camera device. Raspberry Pi 4 and ESP8266 experiments are legacy and are not part of the active build.
