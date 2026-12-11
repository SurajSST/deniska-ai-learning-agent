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

## Other free-tier candidate

Cloudflare Workers AI documents a 10,000-neuron daily free allocation; on the Workers Free plan, requests fail after the limit, while Workers Paid usage can incur charges. Its standard inference commitment says inputs and outputs are not retained after processing and are not used to train models. Its catalog offers multilingual Whisper ASR and English Aura-2 TTS, but Aura-2 is priced at $0.03 per 1,000 characters. The former multilingual MeloTTS model was deprecated on 2026-11-20. MiniMax Speech 2.8 lists 40+ languages, but it is a third-party provider priced at $0.0001 per character. This does not yet establish an NPR 0 Nepali speech-output route. Any use also needs review of account eligibility, provider terms, Nepali quality, quota enforcement and data flow.

Hugging Face Inference Providers grants free accounts $0.10 in monthly inference credits, subject to change; additional requests require purchasing credits. That is useful for experimentation but is not a dependable ongoing free voice service.

Treat Cloudflare as a candidate for a later provider review, not an enabled integration. Any implementation must avoid transcript persistence, remain on a no-billing account, fail closed at the daily limit, and verify English/Nepali speech quality and student-data terms before activation.

## Current code state

- The backend has an authenticated live-audio WebSocket contract, but live voice is disabled by default.
- Gemini Live and Gemini text/image routes are blocked. The configured text-AI default is also disabled until a student-suitable provider is selected.
- The ESP32-S3 streams audio only during an authenticated server session and receives audio replies from the server. It does no local AI inference.
- The student UI now detects any enabled native-voice provider; while none is approved, the UI disables voice start and the device endpoints reject start requests before enabling the microphone or sending audio.
- Remote camera controls and a same-origin student live view are implemented. The camera sends at most one bounded JPEG frame per second after an explicit start command; the server retains only the latest frame in process RAM for a short TTL.
- No complete student-safe, native, NPR 0 voice provider is currently configured. End-to-end AI conversation and image understanding remain gated on provider review and a live backend deployment.

## Required before enabling conversation

1. Choose a provider whose current terms allow a school service likely to be accessed by minors.
2. Verify English and Nepali input and output quality, latency from Nepal, quota reset behavior, and data retention.
3. Ensure the account cannot incur charges and the server stops at the free quota without fallback.
4. Keep keys only on the server; add per-student quotas and transient media handling.
5. Validate one full student session from S3 microphone → server → response audio → S3 speaker before enabling it in the frontend.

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
