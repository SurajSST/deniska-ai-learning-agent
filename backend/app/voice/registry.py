from backend.app.core.config import settings
from backend.app.voice.contracts import VoiceProviderInfo
from backend.app.voice.providers.gemini_live import GeminiLiveProvider


def list_voice_providers() -> list[VoiceProviderInfo]:
    gemini_ready = bool(
        settings.live_voice_enabled
        and settings.live_voice_free_tier_confirmed
        and settings.live_voice_provider == "gemini"
        and settings.ai_api_key
        and settings.ai_api_key.get_secret_value().strip()
    )
    return [
        VoiceProviderInfo(
            provider_id="gemini",
            display_name="Gemini Live",
            native_speech_to_speech=True,
            enabled=gemini_ready,
            reason="" if gemini_ready else "Disabled until no-billing access, free-tier eligibility, and privacy terms are verified.",
        ),
        VoiceProviderInfo(
            provider_id="openai_realtime",
            display_name="OpenAI Realtime",
            native_speech_to_speech=True,
            enabled=False,
            reason="Not enabled: paid usage is incompatible with Deniska's NPR 0 rule.",
        ),
    ]


def get_live_voice_provider():
    if not settings.live_voice_enabled:
        raise RuntimeError("Live voice is disabled by the NPR 0 safety gate.")
    if not settings.live_voice_free_tier_confirmed:
        raise RuntimeError("Live voice is blocked until no-billing free-tier eligibility is verified.")
    if settings.live_voice_provider == "gemini":
        if not settings.ai_api_key or not settings.ai_api_key.get_secret_value().strip():
            raise RuntimeError("Gemini API key is not configured on the server.")
        return GeminiLiveProvider()
    raise RuntimeError("The selected native voice provider is not implemented or enabled.")
