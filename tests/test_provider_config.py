import pytest
from pydantic import ValidationError

from backend.app.admin.routes import AdminSettings


def test_cloud_provider_requires_https_for_custom_endpoint():
    with pytest.raises(ValidationError):
        AdminSettings(provider="openai", model="example", base_url="http://api.example.test/v1")


def test_cloud_provider_rejects_private_ip_endpoint():
    with pytest.raises(ValidationError):
        AdminSettings(provider="openai", model="example", base_url="https://127.0.0.1:9000/v1")


def test_local_provider_accepts_loopback_ollama_endpoint():
    config = AdminSettings(provider="local", model="llama3.2", base_url="http://127.0.0.1:11434/v1")
    assert config.base_url == "http://127.0.0.1:11434/v1"


def test_local_provider_rejects_non_loopback_endpoint():
    with pytest.raises(ValidationError):
        AdminSettings(provider="local", model="llama3.2", base_url="http://192.168.1.20:11434/v1")


def test_provider_endpoint_rejects_embedded_credentials():
    with pytest.raises(ValidationError):
        AdminSettings(provider="openai", model="example", base_url="https://user:password@example.test/v1")


def test_gemini_provider_accepts_google_https_endpoint():
    config = AdminSettings(
        provider="gemini",
        model="gemini-model",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    )
    assert config.provider == "gemini"


def test_gemini_provider_rejects_http_endpoint():
    with pytest.raises(ValidationError):
        AdminSettings(
            provider="gemini",
            model="gemini-model",
            base_url="http://generativelanguage.googleapis.com/v1beta/openai/",
        )

def test_disabled_is_the_default_admin_provider():
    assert AdminSettings().provider == "disabled"


def test_gemini_registry_is_blocked_for_student_service(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings
    from backend.app.providers.openai_compatible import ProviderConfigurationError
    from backend.app.providers.registry import get_provider

    monkeypatch.setattr(settings, "ai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "ai_base_url", None)
    with pytest.raises(ProviderConfigurationError, match="unavailable for this student-facing service"):
        get_provider("gemini", model="gemini-test-model")


def test_openai_compatible_providers_validate_in_admin_and_registry(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings
    from backend.app.providers.openai_compatible import ProviderConfigurationError
    from backend.app.providers.registry import get_provider

    for provider_name in ("groq", "openrouter", "openai_compatible"):
        config = AdminSettings(
            provider=provider_name,
            model="llama-test",
            base_url="https://api.example.test/v1/",
        )
        assert config.provider == provider_name
        with pytest.raises(ValidationError):
            AdminSettings(provider=provider_name, model="llama-test", base_url="http://api.example.test/v1")

    monkeypatch.setattr(settings, "ai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "ai_base_url", None)
    with pytest.raises(ProviderConfigurationError, match="AI_BASE_URL"):
        get_provider("groq", model="llama-test")

    provider = get_provider("groq", model="llama-test", base_url="https://api.groq.com/openai/v1")
    assert provider.client.base_url == "https://api.groq.com/openai/v1"