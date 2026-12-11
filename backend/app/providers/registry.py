from backend.app.core.config import settings
from backend.app.providers.openai_compatible import (
    OpenAICompatibleProvider,
    ProviderConfigurationError,
)


def get_provider(provider_name: str, *, model: str, base_url: str = ""):
    """Build a provider using admin-selected settings and env-only secrets."""
    name = provider_name.strip().lower()
    if name == "gemini":
        raise ProviderConfigurationError(
            "Gemini API is unavailable for this student-facing service under its current age terms."
        )
    selected_model = model.strip() or (settings.ai_model or "").strip()
    if name == "disabled":
        raise ProviderConfigurationError(
            "AI tutoring is not connected. Choose a provider in the admin console."
        )
    if name not in {"openai", "local", "openai_compatible", "gemini", "groq", "openrouter"}:
        raise ProviderConfigurationError("The selected AI provider is not supported.")
    if not selected_model:
        raise ProviderConfigurationError(
            "Set a model name in the private admin console or AI_MODEL environment variable."
        )

    if name in {"openai", "openai_compatible", "gemini", "groq", "openrouter"}:
        api_key = settings.ai_api_key.get_secret_value() if settings.ai_api_key else ""
        if not api_key:
            raise ProviderConfigurationError(
                f"Set AI_API_KEY in the server environment before enabling {name}."
            )
        endpoint = base_url.strip() or settings.ai_base_url or (
            "https://generativelanguage.googleapis.com/v1beta/openai/"
            if name == "gemini" else "https://api.openai.com/v1"
        )
        if name in {"groq", "openrouter", "openai_compatible"} and not (base_url.strip() or settings.ai_base_url):
            raise ProviderConfigurationError("Set AI_BASE_URL for the selected OpenAI-compatible provider.")
    else:
        # Ollama's OpenAI-compatible endpoint accepts a placeholder local key.
        api_key = "ollama"
        endpoint = base_url.strip() or settings.ai_base_url or "http://127.0.0.1:11434/v1"

    return ConfiguredProvider(
        client=OpenAICompatibleProvider(
            api_key=api_key,
            base_url=endpoint,
            timeout=settings.ai_timeout_seconds,
        ),
        model=selected_model,
    )


class ConfiguredProvider:
    def __init__(self, *, client: OpenAICompatibleProvider, model: str) -> None:
        self.client = client
        self.model = model

    async def generate(self, *, system_prompt: str, user_message: str, context=None, image_data=None, image_mime_type=None, max_output_tokens=1200) -> str:
        return await self.client.generate(
            model=self.model,
            system_prompt=system_prompt,
            user_message=user_message,
            context=context,
            image_data=image_data,
            image_mime_type=image_mime_type,
            max_output_tokens=max_output_tokens,
        )
