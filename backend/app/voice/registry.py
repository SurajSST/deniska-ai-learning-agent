from backend.app.core.config import settings
from backend.app.voice.contracts import VoiceProviderInfo
from backend.app.voice.providers.gemini_live import GeminiLiveProvider


def list_voice_providers() -> list[VoiceProviderInfo]:
    return [
        VoiceProviderInfo(
            provider_id="gemini",
            display_name="Gemini Live",
            native_speech_to_speech=True,
            enabled=False,
            reason="Unavailable for this student-facing service under the Gemini API age terms.",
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
        and selected.native_speech_to_speech
    )


def get_live_voice_provider():
    if settings.live_voice_provider == "gemini":
        raise RuntimeError("Gemini Live is not available for this student-facing service.")
    if not settings.live_voice_enabled:
        raise RuntimeError("Live voice is disabled by the NPR 0 safety gate.")
    if not settings.live_voice_free_tier_confirmed:
        raise RuntimeError("Live voice is blocked until no-billing free-tier eligibility is verified.")
    raise RuntimeError("The selected native voice provider is not implemented or enabled.")
