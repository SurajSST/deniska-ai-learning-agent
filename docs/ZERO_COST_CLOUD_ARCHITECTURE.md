# Deniska zero-cost cloud architecture

Last updated: 2026-12-07.

## Non-negotiable budget policy

Deniska's cloud runtime and AI integrations must operate at **NPR 0 spend**. Do not purchase hosting, subscriptions, domains, API credits, paid databases, or paid AI plans. Do not enable billing, attach a payment method, activate pay-as-you-go, or accept a trial that can later charge money.

A service is eligible only when its required features are available without payment details or billing activation. A provider's advertised "free tier" is not sufficient evidence by itself: verify current eligibility, limits, region availability, terms, data policy and whether the selected feature requires a card before adopting it.

If no eligible free service can meet a requirement, keep that capability disabled or run a reduced mode. Never silently fall back to a paid service.

## Architecture

- **Device layer:** ESP32-S3 and ESP32-CAM connect outbound over TLS to the cloud API. No inbound router port forwarding.
- **Backend:** retain the existing FastAPI application. Keep device authorization, rate limiting, bounded media handling, provider adapters and application logic in the backend.
- **AI:** use only a provider/model endpoint whose current terms explicitly allow the required usage at zero cost without billing activation. Keep provider credentials server-side. If no qualifying endpoint is configured or its free quota is exhausted, return a clear unavailable/try-later response.
- **Persistence:** prefer the existing application database only if a verified no-cost allowance is available. Store only accounts, device metadata, consent/preferences, learning progress, quiz results and necessary audit metadata. Do not store raw audio/video by default.
- **Media:** process short, explicitly requested audio clips and on-demand camera frames in bounded RAM buffers. Release buffers after processing. No continuous recording, media archive or automatic frame upload.
- **Development:** local PC is a development/test workstation only. It is not the production runtime server.

## Mandatory cost guardrails

1. No payment card, billing account, paid trial, auto-upgrade or pay-as-you-go configuration.
2. Set application-side per-device and per-user request limits, payload-size limits, concurrency limits and conservative timeouts.
3. Track free-quota consumption where the provider exposes usage data; alert before limits and stop requests at the configured safety threshold.
4. Treat quota exhaustion, provider errors and uncertain billing status as **closed**: disable that integration rather than retrying indefinitely or switching to a paid endpoint.
5. Disable optional high-cost features by default, including realtime streaming, high frame rates, large media payloads and unnecessary background jobs.
6. Do not promise uninterrupted uptime, unlimited AI calls or production-grade realtime performance on free services.
7. Before enabling any provider, document the exact free plan, no-card/billing requirement, quota, region, data handling, expiry/sleep behavior and verified date.
8. Review provider terms and privacy implications before sending student data, voice or images. Avoid sending identifying or sensitive student information.

## Degraded-mode behavior

- If cloud hosting is unavailable, devices show a connection/unavailable state and do not attempt paid fallback.
- If an AI free quota is exhausted, return a friendly quota-exhausted response and wait for the quota reset or an owner-approved alternative that also meets the zero-cost policy.
- If database free capacity is unavailable, pause new persistent writes safely; do not switch to a paid database.
- Device safety functions must remain local and deterministic. Cloud/AI failures must never trigger servo movement.

## Provider selection checklist

A provider is not approved until all answers are verified:

- Can the required FastAPI routes and protocols run on the free plan?
- Are secure WebSockets/streaming supported for the required session length and traffic?
- Is the service available in a region with acceptable latency to Nepal?
- Is signup possible without a payment method or billing activation?
- Can spending be technically prevented, not merely monitored?
- What are the exact compute, bandwidth, request, storage and AI quotas?
- Does the service sleep, expire, throttle or suspend the app?
- What are the provider's data-use, retention and student-privacy terms?

Record verified provider-specific choices in a separate decision entry. Until then, keep the architecture provider-neutral and do not deploy.

## Branch and deployment controls

- Make source and documentation changes on the existing GitHub `development` branch only.
- Never create a new branch for this work.
- Keep `main` unchanged.
- Do not deploy, enable billing, or create paid resources. Deployment requires integration tests and explicit owner approval, and must still satisfy the NPR 0 policy.
