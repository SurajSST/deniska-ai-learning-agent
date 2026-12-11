# Live voice and multimodal provider readiness

Last reviewed: 2026-12-11.

## Target architecture

- ESP32-S3 captures bounded mono audio chunks and forwards them to the authenticated backend. It does no speech recognition, language-model inference, image analysis, or web search locally.
- ESP32-CAM sends a small JPEG frame directly to the backend only after the signed-in student starts the camera. The S3 supplies Wi-Fi and paired device identity to the CAM over UART.
- The server owns the provider keys and performs speech recognition, curriculum-grounded question answering, reviewed web/image search, optional image understanding, and speech synthesis. Reply audio returns through the S3 speaker.
- Audio and images are accepted only during an explicit student action, held transiently, and not written to project storage. Each provider must have its own hard quota; reaching a no-cost limit stops the request and never triggers a paid fallback.

## Google API evaluation

| Capability | Current Google option | No-cost limitation | Project decision |
|---|---|---|---|
| Web and image search | Custom Search JSON API | Closed to new customers; the current documentation says it ends on 2027-01-01. Its 100 free searches/day is for existing customers only. | Do not build on this API for a new deployment. |
| Image analysis | Cloud Vision API | First 1,000 feature units/month are free, then usage is metered. The free tier is not a hard stop on a billed account. | Keep disabled under the NPR 0/no-billing rule. |
| Speech to text | Cloud Speech-to-Text V1 | Up to 60 minutes/month free; usage beyond the allowance is billed. V2 is metered from the first minute in the current pricing table. | Do not send student audio to it without an enforced no-charge cap. |
| Text to speech | Cloud Text-to-Speech | Billing must be enabled and Google says overage beyond free characters is automatically charged. | Do not configure it for this project. |
| Gemini question answering/live audio | Gemini API | Current additional terms require API users to be 18+ and prohibit API clients directed to or likely accessed by under-18s. Unpaid usage may also be used to improve products and reviewed by people. | Hard-disabled for this student-facing app. |

These limits make the requested Google-only API chain incompatible with the project's NPR 0 and no-billing rule. Do not store Google API keys in firmware or browser code.

## Bilingual no-charge pipeline

The backend now has a turn-based path designed for the existing S3 microphone and speaker:

1. The server detects a short pause in incoming 16 kHz PCM and buffers at most 12 seconds for one turn.
2. Cloudflare Workers AI Whisper transcribes Nepali or English; Qwen3 produces a brief answer in the same language.
3. Azure Speech synthesizes English with Jenny or Nepali with Hemkala and returns 24 kHz PCM to the S3 speaker.
4. The server discards turn audio and transcript after the response. The ESP32 mutes microphone transmission while the answer plays to prevent speaker echo.

Cloudflare Workers Free currently includes 10,000 neurons per day and rejects further requests when the free allocation is exhausted. Workers Paid can charge above that allowance, so this project must use a non-billing Free account. Cloudflare documents zero retention for standard inference and says it does not use the content to train models. Azure Speech F0 lists 5 hours of real-time transcription and 500,000 neural-TTS characters per month; keep the resource at F0 and do not upgrade it to S0. Azure lists Nepali voices `ne-NP-HemkalaNeural` and `ne-NP-SagarNeural`.

The code is intentionally off by default. It also requires a separate server-side confirmation that provider terms allow this student-facing use and that required consent has been reviewed. No credentials or real student audio were used for tests. This pipeline is turn-based and half-duplex; it is not a native interruptible speech-to-speech model.

## Current code state

- The backend has an authenticated turn-based voice WebSocket and mocked Cloudflare/Azure adapters. `LIVE_VOICE_ENABLED`, `LIVE_VOICE_FREE_TIER_CONFIRMED`, and `LIVE_VOICE_STUDENT_TERMS_CONFIRMED` all default to false.
- Gemini Live and OpenAI Realtime remain disabled. OpenAI Realtime is separately metered and does not meet the no-payment requirement.
- The student UI and device endpoints enable voice only when the selected pipeline, server credentials, free-plan confirmation, and student-use confirmation are all present.
- The ESP32-S3 sends PCM only during an authenticated session, pauses transmission while the server is processing or playing a reply, and receives 24 kHz PCM. It performs no local AI inference.
- The tests exercise audio framing, pause-based turn detection, language-to-voice selection, and a mocked full Cloudflare-to-Azure response. A real conversation still requires free-tier accounts, private server credentials, and one hardware session.
- Remote camera controls and a same-origin student live view are implemented. The camera sends at most one bounded JPEG frame per second after an explicit start command; the server retains only the latest frame in process RAM for a short TTL.
- Raw audio and transcripts are not persisted by the voice route. Cloudflare and Azure remain external processors and must be reviewed for student-use terms and consent before activation.

## Required before enabling conversation

1. An account owner must verify Cloudflare Workers Free and Azure Speech F0 are active and cannot incur charges; the app has no paid fallback.
2. Review current provider terms for the student-facing use and complete any required consent before setting `LIVE_VOICE_STUDENT_TERMS_CONFIRMED=true`.
3. Put credentials only in the backend environment. Set `LIVE_VOICE_PROVIDER=cloudflare_azure`, then explicitly enable the free-tier and student-use gates only after review.
4. Confirm the backend URL uses TLS and is reachable from the device.
5. Validate Nepali and English microphone turns, output pronunciation, echo muting, session limits and daily quota behavior on the S3 before routine use.

## References

- [Gemini API additional terms](https://aistudio.google.com/docs/terms)
- [Google Custom Search JSON API overview and end-of-service notice](https://developers.google.com/custom-search/v1/overview)
- [Cloud Vision pricing](https://cloud.google.com/vision/pricing)
- [Cloud Speech-to-Text pricing](https://cloud.google.com/speech-to-text/pricing)
- [Cloud Text-to-Speech pricing](https://cloud.google.com/text-to-speech/pricing)
- [Cloudflare Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)
- [Cloudflare Workers AI data usage](https://developers.cloudflare.com/workers-ai/platform/data-usage/)
- [Cloudflare Workers AI model catalog](https://developers.cloudflare.com/workers-ai/models/)
- [Cloudflare Aura-2 English TTS model and pricing](https://developers.cloudflare.com/workers-ai/models/aura-2-en/)
- [Cloudflare MeloTTS deprecation notice](https://developers.cloudflare.com/changelog/post/2026-11-05-planned-model-deprecations/)
- [Cloudflare MiniMax Speech 2.8 HD model and pricing](https://developers.cloudflare.com/ai/models/minimax/speech-2.8-hd/)
- [Hugging Face Inference Providers pricing](https://huggingface.co/docs/inference-providers/pricing)
- [Cloudflare Agents voice behavior](https://developers.cloudflare.com/agents/agent-class/communication-channels/voice/)
- [Deepgram terms](https://deepgram.com/terms) and [privacy notice](https://deepgram.com/privacy)
