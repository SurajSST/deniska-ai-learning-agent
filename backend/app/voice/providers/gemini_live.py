"""Disabled Gemini Live adapter placeholder.

The current Gemini API terms exclude applications directed to or likely to be
accessed by under-18s. Deniska is a school-learning service, so this adapter must
remain unavailable for the current product audience.
"""


class GeminiLiveProvider:
    provider_id = "gemini"

    async def connect(self, *, system_instruction: str):
        raise RuntimeError("Gemini Live is not available for this student-facing service.")
