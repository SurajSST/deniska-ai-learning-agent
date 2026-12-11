from __future__ import annotations

from dataclasses import dataclass
from typing import AsyncIterator, Protocol


VoiceEvent = bytes | dict[str, str]


@dataclass(frozen=True)
class VoiceProviderInfo:
    provider_id: str
    display_name: str
    native_speech_to_speech: bool
    enabled: bool
    reason: str = ""


class LiveVoiceSession(Protocol):
    async def send_audio(self, pcm16_16khz: bytes) -> None: ...
    def receive_events(self) -> AsyncIterator[VoiceEvent]: ...
    async def close(self) -> None: ...


class LiveVoiceProvider(Protocol):
    provider_id: str

    async def connect(self, *, system_instruction: str) -> LiveVoiceSession: ...
