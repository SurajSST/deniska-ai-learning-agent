# Unified Deniska AI Chat and Voice

## Owner-approved experience
- PC browser: student-authenticated chat board with selectable learning agents, subject/grade context, and in-tab conversation history.
- ESP32-S3: native live voice using INMP441 input and MAX98357A output.
- Both clients use the same FastAPI application, student identity, AI provider configuration, and quota controls.
- Existing Learning Hub, Student Space, AI Agents, and Device Management remain in place.

## PC chat implementation
- Entry page: website/chat.html.
- Uses existing student login cookie and CSRF-protected POST /api/v1/agents/run.
- Uses existing agent catalogue (tutor, manager, homework, revision, entrance, voice).
- Conversation context is sent as a bounded recent-turn prompt; history is held only in the current browser tab and is not persisted by this page.
- The existing student AI quota and server-side provider configuration apply.

## ESP32-S3 voice implementation
- Existing authenticated native-audio WebSocket: /api/v1/voice/live.
- Device sends PCM16 mono 16 kHz and receives PCM16 mono 24 kHz.
- Existing firmware calls DeniskaAudio::update() and uses the documented INMP441/MAX98357A pins.
- Device authentication uses X-Device-Token; provider credentials remain server-side.

## Important status and safeguards
- PC chat requires a configured eligible server-side AI provider and a signed-in student account.
- Live voice remains disabled until the provider's no-card/no-billing eligibility, quota, region, privacy terms and zero-cost status are explicitly verified. Do not turn on billing or paid fallback.
- OpenAI Realtime is not enabled under the NPR 0 policy.
- No deployment, firmware upload, hardware flashing, or changes to main are part of this source update.
- The PC chat board does not imply that a live voice provider is already available.
