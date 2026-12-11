from __future__ import annotations

from collections.abc import AsyncIterator

from backend.app.core.config import settings


class GeminiLiveSession:
    def __init__(self, client, context_manager, session) -> None:
        self._client = client
        self._context_manager = context_manager
        self._session = session
        self._closed = False

    async def send_audio(self, pcm16_16khz: bytes) -> None:
        from google.genai import types

        if self._closed:
            raise RuntimeError("Voice session is closed.")
        if not pcm16_16khz or len(pcm16_16khz) > 8192 or len(pcm16_16khz) % 2:
            raise ValueError("Audio chunk must be 2-byte aligned and at most 8192 bytes.")
        await self._session.send_realtime_input(
            audio=types.Blob(data=pcm16_16khz, mime_type="audio/pcm;rate=16000")
        )

    async def receive_audio(self) -> AsyncIterator[bytes]:
        while not self._closed:
            async for response in self._session.receive():
                content = response.server_content
                if content is None:
                    continue
                if content.interrupted:
                    yield b""
                if content.model_turn:
                    for part in content.model_turn.parts:
                        if part.inline_data and part.inline_data.data:
                            yield bytes(part.inline_data.data)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._context_manager.__aexit__(None, None, None)
        self._client.close()


class GeminiLiveProvider:
    provider_id = "gemini"

    async def connect(self, *, system_instruction: str) -> GeminiLiveSession:
        if not settings.live_voice_enabled:
            raise RuntimeError("Native live voice is disabled by the NPR 0 safety gate.")
        if not settings.live_voice_free_tier_confirmed:
            raise RuntimeError(
                "Live voice is blocked until no-billing free-tier eligibility is verified."
            )
        if not settings.ai_api_key or not settings.ai_api_key.get_secret_value().strip():
            raise RuntimeError("Gemini API key is not configured on the server.")
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.ai_api_key.get_secret_value(),
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        config = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            system_instruction=system_instruction,
        )
        context_manager = client.aio.live.connect(
            model=settings.live_voice_model,
            config=config,
        )
        try:
            session = await context_manager.__aenter__()
        except Exception:
            client.close()
            raise
        return GeminiLiveSession(client, context_manager, session)
