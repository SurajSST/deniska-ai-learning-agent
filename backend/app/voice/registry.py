from backend.app.core.config import settings
from backend.app.voice.contracts import VoiceProviderInfo
from backend.app.voice.providers.cloudflare_azure import (
    CloudflareAzureVoiceProvider,
    voice_provider_configured,
)
from backend.app.voice.providers.gemini_live import GeminiLiveProvider


def list_voice_providers() -> list[VoiceProviderInfo]:
    free_tier_ready = settings.live_voice_free_tier_confirmed
    credentials_ready = voice_provider_configured()
    return [
        VoiceProviderInfo(
            provider_id="gemini",
            display_name="Gemini Live",
            native_speech_to_speech=True,
            enabled=False,
            reason="Unavailable for this student-facing service under the Gemini API age terms.",
        ),
        VoiceProviderInfo(
            provider_id="cloudflare_azure",
            display_name="Workers AI + Azure Speech",
            native_speech_to_speech=False,
            enabled=bool(
                settings.live_voice_enabled
                and free_tier_ready
                and settings.live_voice_student_terms_confirmed
                and settings.live_voice_provider == "cloudflare_azure"
                and credentials_ready
            ),
            reason=(
                ""
                if credentials_ready and free_tier_ready and settings.live_voice_student_terms_confirmed
                else "Disabled until free-plan eligibility, student-use terms, required consent, and credentials are confirmed."
            ),
        ),
        VoiceProviderInfo(
            provider_id="openai_realtime",
            display_name="OpenAI Realtime",
            native_speech_to_speech=True,
            enabled=False,
            reason="Not enabled: paid usage is incompatible with Deniska's NPR 0 rule.",
        ),
    ]


def is_live_voice_available() -> bool:
    selected = next(
        (item for item in list_voice_providers() if item.provider_id == settings.live_voice_provider),
        None,
    )
    return bool(
        settings.live_voice_enabled
        and settings.live_voice_free_tier_confirmed
        and selected
        and selected.enabled
    )


def get_live_voice_provider():
    if settings.live_voice_provider == "gemini":
        raise RuntimeError("Gemini Live is not available for this student-facing service.")
    if not settings.live_voice_enabled:
        raise RuntimeError("Live voice is disabled by the NPR 0 safety gate.")
    if not settings.live_voice_free_tier_confirmed:
        raise RuntimeError("Live voice is blocked until no-billing free-tier eligibility is verified.")
    if not settings.live_voice_student_terms_confirmed:
        raise RuntimeError("Live voice is blocked until student-use terms and required consent are reviewed.")
    if settings.live_voice_provider == "cloudflare_azure" and voice_provider_configured():
        return CloudflareAzureVoiceProvider()
    raise RuntimeError("The selected live voice provider is not configured or enabled.")
