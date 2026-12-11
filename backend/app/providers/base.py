from typing import Protocol

class LLMProvider(Protocol):
    async def generate(
        self, *, system_prompt: str, user_message: str, context: list[str] | None = None
    ) -> str:
        ...
