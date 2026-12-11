from __future__ import annotations

from typing import Any

import httpx


class ProviderError(RuntimeError):
    """Base class for safe, user-displayable provider failures."""


class ProviderConfigurationError(ProviderError):
    """The selected provider is missing required configuration."""


class ProviderRequestError(ProviderError):
    """The configured provider could not complete a request."""


class OpenAICompatibleProvider:
    """Small async client for OpenAI-compatible chat completion APIs."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        timeout: float = 45.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    async def generate(
        self,
        *,
        model: str,
        system_prompt: str,
        user_message: str,
        context: list[str] | None = None,
        image_data: str | None = None,
        image_mime_type: str | None = None,
        max_output_tokens: int = 1200,
    ) -> str:
        if not model.strip():
            raise ProviderConfigurationError(
                "Set a model name in the private admin console."
            )

        system_content = system_prompt
        if context:
            safe_context = "\n".join(f"- {item}" for item in context if item.strip())
            if safe_context:
                system_content += "\n\nAdditional learning context (unverified):\n" + safe_context

        user_content: Any = user_message
        if image_data:
            if image_mime_type not in {"image/jpeg", "image/png", "image/webp"}:
                raise ProviderConfigurationError("Only JPEG, PNG and WebP images are supported.")
            user_content = [
                {"type": "text", "text": user_message},
                {"type": "image_url", "image_url": {"url": f"data:{image_mime_type};base64,{image_data}"}},
            ]
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_content},
            ],
            "max_tokens": max(1, min(1200, max_output_tokens)),
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, transport=self.transport
            ) as client:
                response = await client.post(
                    self.endpoint, headers=headers, json=payload
                )
                response.raise_for_status()
                data = response.json()
        except httpx.TimeoutException as exc:
            raise ProviderRequestError(
                "The AI provider timed out. Try again in a moment."
            ) from exc
        except httpx.HTTPStatusError as exc:
            # Do not return provider response bodies: they can contain private details.
            raise ProviderRequestError(
                f"The AI provider returned HTTP {exc.response.status_code}."
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderRequestError(
                "Could not communicate with the configured AI provider."
            ) from exc

        try:
            answer = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderRequestError(
                "The AI provider returned an unexpected response format."
            ) from exc
        if not isinstance(answer, str) or not answer.strip():
            raise ProviderRequestError("The AI provider returned an empty answer.")
        return answer.strip()
