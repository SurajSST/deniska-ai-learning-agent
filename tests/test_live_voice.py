import asyncio

import pytest

from backend.app.voice.limits import InMemoryVoiceLimits, VoiceQuotaExceeded
from backend.app.voice.registry import list_voice_providers


def test_live_voice_provider_is_disabled_by_default(monkeypatch):
    from backend.app.core.config import settings

    monkeypatch.setattr(settings, "live_voice_enabled", False)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", False)
    providers = {item.provider_id: item for item in list_voice_providers()}
    assert providers["gemini"].native_speech_to_speech is True
    assert providers["gemini"].enabled is False
    assert providers["cloudflare_azure"].native_speech_to_speech is False
    assert providers["cloudflare_azure"].enabled is False
    assert providers["openai_realtime"].enabled is False


def test_live_voice_requires_explicit_no_billing_free_tier_confirmation(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_provider", "gemini")
    monkeypatch.setattr(settings, "ai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", False)
    providers = {item.provider_id: item for item in list_voice_providers()}
    assert providers["gemini"].enabled is False


def test_live_voice_remains_unavailable_even_after_free_tier_confirmation(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.voice.registry import is_live_voice_available

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_provider", "gemini")
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", True)
    providers = {item.provider_id: item for item in list_voice_providers()}
    assert providers["gemini"].enabled is False
    assert is_live_voice_available() is False


def test_provider_registry_blocks_unverified_free_tier(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.voice.registry import get_live_voice_provider

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", False)
    with pytest.raises(RuntimeError, match="no-billing free-tier eligibility"):
        get_live_voice_provider()


def test_provider_registry_blocks_gemini_even_with_configuration(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.voice.registry import get_live_voice_provider

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", True)
    monkeypatch.setattr(settings, "live_voice_provider", "gemini")
    with pytest.raises(RuntimeError, match="Gemini Live is not available"):
        get_live_voice_provider()


def test_bilingual_provider_stays_disabled_without_no_charge_confirmation(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings
    from backend.app.voice.registry import get_live_voice_provider, is_live_voice_available

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", False)
    monkeypatch.setattr(settings, "live_voice_provider", "cloudflare_azure")
    monkeypatch.setattr(settings, "live_voice_cloudflare_account_id", "a" * 32)
    monkeypatch.setattr(settings, "live_voice_cloudflare_api_token", SecretStr("test-token"))
    monkeypatch.setattr(settings, "live_voice_azure_speech_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "live_voice_azure_speech_region", "eastus")
    assert is_live_voice_available() is False
    with pytest.raises(RuntimeError, match="no-billing free-tier eligibility"):
        get_live_voice_provider()


def test_bilingual_provider_becomes_available_only_after_both_gates(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings
    from backend.app.voice.providers.cloudflare_azure import CloudflareAzureVoiceProvider
    from backend.app.voice.registry import get_live_voice_provider, is_live_voice_available

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", True)
    monkeypatch.setattr(settings, "live_voice_student_terms_confirmed", True)
    monkeypatch.setattr(settings, "live_voice_model", "@cf/qwen/qwen3-30b-a3b-fp8")
    monkeypatch.setattr(settings, "live_voice_provider", "cloudflare_azure")
    monkeypatch.setattr(settings, "live_voice_cloudflare_account_id", "a" * 32)
    monkeypatch.setattr(settings, "live_voice_cloudflare_api_token", SecretStr("test-token"))
    monkeypatch.setattr(settings, "live_voice_azure_speech_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "live_voice_azure_speech_region", "eastus")
    assert is_live_voice_available() is True
    assert isinstance(get_live_voice_provider(), CloudflareAzureVoiceProvider)


def test_bilingual_provider_stays_disabled_until_student_terms_are_confirmed(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings
    from backend.app.voice.registry import get_live_voice_provider, is_live_voice_available

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", True)
    monkeypatch.setattr(settings, "live_voice_student_terms_confirmed", False)
    monkeypatch.setattr(settings, "live_voice_provider", "cloudflare_azure")
    monkeypatch.setattr(settings, "live_voice_model", "@cf/qwen/qwen3-30b-a3b-fp8")
    monkeypatch.setattr(settings, "live_voice_cloudflare_account_id", "a" * 32)
    monkeypatch.setattr(settings, "live_voice_cloudflare_api_token", SecretStr("test-token"))
    monkeypatch.setattr(settings, "live_voice_azure_speech_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "live_voice_azure_speech_region", "eastus")
    assert is_live_voice_available() is False
    with pytest.raises(RuntimeError, match="student-use terms"):
        get_live_voice_provider()


def test_gemini_live_connection_is_blocked_without_free_tier_confirmation(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.voice.providers.gemini_live import GeminiLiveProvider

    monkeypatch.setattr(settings, "live_voice_enabled", True)
    monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", False)

    with pytest.raises(RuntimeError, match="Gemini Live is not available"):
        asyncio.run(GeminiLiveProvider().connect(system_instruction="test"))


def test_voice_limits_reject_concurrent_session_and_apply_daily_budget():
    limits = InMemoryVoiceLimits()
    day = limits.start("device-a", 120)
    try:
        limits.start("device-a", 120)
    except VoiceQuotaExceeded:
        pass
    else:
        raise AssertionError("Expected concurrent session to be rejected")

    limits.finish("device-a", day, 120)
    try:
        limits.start("device-a", 120)
    except VoiceQuotaExceeded:
        pass
    else:
        raise AssertionError("Expected daily budget to be enforced")
