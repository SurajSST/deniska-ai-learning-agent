# Native voice and AI provider inventory

Last reviewed: 2026-12-11.

## Product rule

Deniska's primary conversational interface is native speech-to-speech. A provider qualifies for the live voice router only if it supports bidirectional streaming audio input and audio output in one live session, including interruption/turn-taking. STT-only, chat-completion-only, and separate TTS pipelines are not live voice providers.

## Native live voice providers

| Provider | Capability | Project status |
|---|---|---|
| Gemini Live | Native real-time audio input/output | Adapter placeholder retained but hard-disabled; current Gemini API age terms exclude a student-facing app likely accessed by under-18s |
| OpenAI Realtime | Native real-time audio input/output | Listed as a future interface option but disabled because paid usage conflicts with NPR 0 |
| Future providers | Must meet the same native audio contract | Add through the LiveVoiceProvider contract; never silently activate |

Cloudflare Workers AI is a possible no-cost candidate, but it is not approved. The Workers Free plan has a 10,000-neuron daily allocation and requests fail at the limit; the Paid plan can charge beyond it. Cloudflare's Agents voice guide defaults to Deepgram Flux/Aura and automatically persists transcript history in Durable Object SQLite. The current catalog does not establish Nepali TTS quality or a complete native speech-to-speech path. Any use needs a separate student-data and provider-terms review, no-billing enforcement, and disabled transcript persistence. See [live voice readiness](LIVE_VOICE_READINESS.md).

Google Custom Search JSON is closed to new customers and scheduled to end on 2027-01-01. Google Cloud Vision, Speech-to-Text, and Text-to-Speech free allowances are not hard no-billing limits; some require billing and/or charge for overages. They are not configured under the NPR 0 project rule. The Gemini API is hard-disabled under its current age terms for this student-facing service.

## Existing text AI

The existing text provider registry remains available for non-live backend tasks. It is not used to fake live voice by chaining STT and TTS. Provider credentials remain server-side.

## Zero-cost controls

- Default live voice state is disabled.
- Session maximum defaults to 120 seconds.
- Local daily voice budget defaults to 300 seconds.
- No provider is currently eligible; the Gemini provider ID always reports disabled.
- No paid fallback or billing activation.
- The in-memory limiter is a development guard only; use shared storage before multi-worker deployment.

## Active hardware boundary

ESP32-S3 is the primary controller with INMP441 I2S microphone and MAX98357A I2S amplifier. ESP32-CAM is a separate on-demand live camera device. Raspberry Pi 4 and ESP8266 experiments are legacy and are not part of the active build.
