# Free AI Voice Router and Installed-App Validation Plan

Status: architecture decision; implementation is staged and must remain disabled until provider eligibility, privacy, and device tests pass.

## Non-negotiable constraints

- NPR 0: never add a paid fallback, paid API, trial-credit dependency, billing account, or payment method.
- Provider secrets stay on the backend. Never put API keys in the website or ESP32 firmware.
- Use only provider plans that can be used without enabling billing. Re-check current terms and limits before activation.
- Do not send student names, account identifiers, school identifiers, contact details, or other unnecessary personal data to external model providers.
- The ESP32-CAM is live-only. Do not persist camera frames or audio recordings for routine voice sessions.
- Work only on the existing `development` branch. Do not deploy as part of this work.

## Recommended architecture

### Primary path: native real-time voice

1. INMP441 captures mono PCM audio on ESP32-S3.
2. ESP32-S3 sends small PCM chunks over the authenticated WebSocket `/api/v1/voice/live`.
3. Backend connects to the configured native speech-to-speech provider.
4. Provider audio chunks are forwarded to ESP32-S3 immediately.
5. ESP32-S3 plays them through MAX98357A.
6. The provider session retains short conversation context; explicit interruption/cancel controls stop the current response when the student speaks again.

The current implementation boundary has a native Gemini Live adapter, a single-provider registry, device authentication, a per-device session limit, and a daily voice budget. It is not yet a verified multi-provider live failover system.

### Fallback path: modular speech pipeline

Native live-audio APIs are not interchangeable. If the primary live provider is unavailable or its quota is exhausted, use a separate turn-based fallback pipeline rather than pretending another text model can accept the same live audio session:

1. Buffer one short utterance in memory and detect end-of-turn.
2. Transcribe the utterance with an eligible free speech-to-text service.
3. Send the transcript plus the recent conversation summary to the next eligible free text model.
4. Stream generated text as it arrives.
5. Convert small text segments to audio with a local, no-cost TTS engine on the backend host.
6. Stream PCM audio segments to ESP32-S3.
7. Delete the temporary audio buffer after the turn completes.

This fallback may have higher latency than native speech-to-speech. The first implementation should favor correctness and no-cost guarantees over pretending every fallback is equally real-time.

## Provider policy

- Primary candidate: Gemini Live, only while the account remains on a no-billing free tier and the exact model is listed as free for that account.
- Runtime safety gate: `LIVE_VOICE_ENABLED=true` is insufficient by itself. `LIVE_VOICE_FREE_TIER_CONFIRMED` must also be explicitly set to `true` only after the administrator confirms that the Google project has no billing account/payment method and the selected Live model is eligible for the free tier. The application defaults this flag to `false`; never set it merely to silence an error.
- If the provider's account-level billing status or no-card eligibility is uncertain, leave the flag `false` and keep native cloud voice disabled. The code cannot independently inspect the Google billing account.
- Text-model fallback candidate: a provider with a verified ongoing $0 plan and no payment method requirement (for example, Groq's free developer plan), using only model IDs currently eligible on that plan.
- Speech-to-text fallback: use a no-cost provider endpoint only after its current quota and data terms are checked.
- Speech output fallback: local TTS first. Do not use Groq Orpheus TTS as a free fallback; its official documentation lists per-character pricing.
- Local fallback: optional Ollama/Piper-style services on the user's own PC/server, only if the host has enough compute and the user explicitly enables them.
- Keep a provider allowlist and an explicit `free_only` policy. A provider response indicating quota exhaustion, rate limit, timeout, or service unavailability may advance to the next eligible provider. Authentication/configuration errors must be surfaced for administrator correction, not endlessly retried.
- Never retry a partially delivered answer on another provider without a turn/response ID and cancellation handling; otherwise the student could hear duplicate answers.
- Maintain per-provider circuit-breaker state and usage counters. Do not assume that switching vendors creates unlimited free capacity.

## Conversation and interruption design

- Give every voice session a server-generated session ID and every student utterance a monotonically increasing turn ID.
- Keep a bounded recent-turn transcript/summary in memory or the existing private data store; never mix context between student devices.
- Every audio/text response carries its turn ID.
- A new utterance cancels the active generation and playback for the previous turn before starting the next turn.
- Ignore late chunks from cancelled turn IDs.
- Use voice activity detection and a short end-of-turn silence window; do not rely only on a fixed recording duration.
- Apply strict maximum chunk size, session duration, daily budget, and per-device concurrency limits.
- Do not persist raw voice audio. If transcript history is enabled later, make retention explicit and minimal.

## Streaming protocol to standardize

Device to server:
- `audio_start`: session ID, turn ID, PCM format/sample rate.
- binary audio chunks: PCM16 mono, 16 kHz.
- `audio_end`: end-of-turn marker.
- `interrupt`: cancel current response and clear speaker queue.
- `stop`: close session.

Server to device:
- `session_ready`: selected mode/provider and audio formats.
- `transcript`: optional recognized text for debugging/UI.
- `response_start`: turn ID and output audio format.
- binary audio chunks: PCM16 mono, 24 kHz (or a negotiated supported rate).
- `response_end`: turn ID.
- `interrupted`, `provider_switched`, `quota_limited`, and safe `session_error` events.

The firmware must reject stale turn IDs and clear its playback queue on interruption. Confirm the actual I2S output sample-rate support before changing the current PCM contract.

## Free-tier and privacy gate

Before enabling any external provider:
1. Confirm its official pricing page says the selected model/endpoint is free.
2. Confirm the free tier does not require a card, billing activation, prepaid credits, or a trial.
3. Record model-specific RPM, TPM, daily limits, and reset timezone where published.
4. Confirm the account dashboard has no billing account or paid upgrade.
5. Review whether prompts/audio may be used to improve provider products. Do not send identifiable student data; for minors, obtain the required school/guardian approval before external processing.
6. Add an application-side hard stop at the configured daily limit. A provider quota error must never trigger a paid route.

Free quotas can change or be withdrawn. The application must fail closed if the free-only status is uncertain.

## Implementation stages

1. **Audit and contracts:** verify current firmware audio format, backend voice provider contracts, current PWA service worker behavior, and tests.
2. **Text-model failover:** implement a provider chain for text generation with mocked tests for 429/quota, timeout, 5xx, invalid credentials, and all-providers-exhausted cases.
3. **Speech fallback:** implement in-memory utterance buffering, STT, streaming text, local TTS, and PCM chunking behind a separate protocol.
4. **Conversation control:** add turn IDs, cancellation, barge-in, stale-chunk rejection, and per-device context isolation.
5. **Native live integration:** keep Gemini Live as the low-latency path only while its no-billing free access is verified; do not claim native multi-provider fallback until another compatible provider is implemented and tested.
6. **Hardware validation:** test mic capture, WebSocket stability, speaker playback, clipping/latency, interruption, Wi-Fi recovery, and session limits on the actual ESP32-S3.
7. **Installed PWA validation:** run Android and desktop tests before deployment (checklists below).

## Android installed-app update test

- Install the PWA once from the supported Android browser.
- Open it from the home-screen icon; verify the install prompt/button is hidden in standalone mode.
- Publish a test build only to a non-production test origin when deployment is explicitly approved.
- With the app closed, reopen it online and verify the new service worker activates and the new version appears.
- With the app open, verify update handling does not interrupt an active voice session; defer reload until the session ends.
- Verify no repeated install prompt, no blank screen, no stale HTML/JS, and no duplicate service-worker registrations.
- Test a normal offline launch separately; do not expect fresh server content while offline.

## Desktop installed-app update test

- Install once from the supported desktop browser (Chrome/Edge).
- Launch from the OS app launcher; verify the install CTA is hidden in standalone mode.
- Verify update after restart and after returning focus to the app.
- Verify a new service worker replaces old cached assets and old caches are removed.
- Verify an active voice session is not forcibly reloaded.
- Test both Windows desktop and at least one supported macOS/Linux desktop if those are target platforms.

## Release gate

Do not deploy until:
- Backend unit/integration tests pass.
- ESP32-S3 firmware builds and physical mic/speaker tests pass.
- Provider fallback tests prove no paid provider can be selected.
- Interruption tests prove old audio cannot continue after a new turn.
- Android and desktop installed-PWA update checklists pass.
- The deployment remains explicitly authorized and within the zero-cost hosting limit.


## Camera and visual-understanding path

The assistant must understand voice and camera context together, not treat camera as a separate photo archive.

### ESP32-CAM to backend

- Keep the ESP32-CAM as a live-only source. Do not write frames to persistent storage, object storage, logs, or student history.
- Keep a short in-memory frame buffer only, with a strict expiry and size limit.
- Prefer on-demand sampling: analyze a frame when the student asks "what is this?", points the camera at something, or requests help with a visible diagram. Do not send every camera frame to a cloud model continuously.
- Attach the selected frame to the same session and turn ID as the spoken question, so the answer can combine the transcript and visual context.
- Discard the frame immediately after the vision request completes or times out.
- Require explicit camera-active indication and a clear pause/stop control. Do not attempt face identification or infer a student's identity.

### Vision provider strategy

- First choice: a currently verified free-tier multimodal model that accepts image + text. Check model-specific image limits, data-use terms, and no-billing eligibility before enabling it.
- Fallback: another independently verified free multimodal model, only if its no-cost access does not require billing or trial credits.
- Local option: a vision-language model on the user's own PC/server, only after confirming available RAM/CPU/GPU and explicit opt-in.
- A text-only model must never be selected for an image-bearing request. If no eligible vision provider is available, explain that visual understanding is temporarily unavailable; do not silently ignore the image.
- Keep vision-provider routing separate from text-only routing, while sharing the same conversation/session and free-only policy.

### Google Lens-like capabilities

- Do not assume Google Lens has a supported public API for embedding Lens directly into Deniska.
- Google ML Kit is a free on-device SDK for Android and offers image labeling, object detection/tracking, and text recognition. It can provide fast local labels/OCR, but it is not a full Google Lens replacement.
- ML Kit is an Android/iOS SDK, not a drop-in feature for the current web PWA, ESP32-CAM firmware, or desktop browser. Add it only if a native Android app/wrapper is deliberately introduced and separately tested.
- For the current shared Android/Desktop PWA and ESP32-CAM workflow, use the backend vision-provider interface as the common path. ML Kit can later be an Android-only optimization, not a required dependency.
- Do not use Google Cloud Vision for this zero-billing project unless its setup can be proven to work without enabling a billing account; the documented free monthly units alone do not satisfy the project's no-billing rule.

### Visual test cases

- Identify common classroom objects and science equipment with confidence-aware wording.
- Read clear printed text and simple labels from a page or diagram; state when text is unclear.
- Answer a spoken question using both the current transcript and the selected live frame.
- Verify that a new spoken turn interrupts the previous answer without mixing frames or context.
- Verify frame expiry/deletion after success, timeout, disconnect, and cancellation.
- Verify no image bytes or image URLs appear in persistent logs, analytics, or student history.
- Verify the system remains usable when camera is paused or no vision provider is eligible.
