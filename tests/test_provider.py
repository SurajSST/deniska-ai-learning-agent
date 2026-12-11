import asyncio
import httpx

from backend.app.providers.openai_compatible import (
    OpenAICompatibleProvider,
    ProviderRequestError,
)


def test_openai_compatible_provider_sends_chat_and_returns_answer():
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("Authorization")
        captured["payload"] = __import__("json").loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "DNA stores genetic information."}}]},
        )

    provider = OpenAICompatibleProvider(
        api_key="test-secret",
        base_url="https://example.test/v1",
        transport=httpx.MockTransport(handler),
    )

    async def run():
        return await provider.generate(
            model="test-model",
            system_prompt="Teach safely.",
            user_message="What is DNA?",
        )

    answer = asyncio.run(run())
    assert answer == "DNA stores genetic information."
    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["payload"]["model"] == "test-model"
    assert captured["payload"]["messages"][1]["content"] == "What is DNA?"


def test_provider_does_not_expose_upstream_error_body():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="private upstream detail")

    provider = OpenAICompatibleProvider(
        api_key="test-secret",
        base_url="https://example.test/v1",
        transport=httpx.MockTransport(handler),
    )

    async def run():
        return await provider.generate(
            model="test-model",
            system_prompt="Teach safely.",
            user_message="Hello",
        )

    try:
        asyncio.run(run())
    except ProviderRequestError as error:
        message = str(error)
    else:
        raise AssertionError("Expected ProviderRequestError")

    assert "HTTP 401" in message
    assert "private upstream detail" not in message
