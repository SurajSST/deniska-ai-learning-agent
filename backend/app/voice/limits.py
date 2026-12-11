from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock


class VoiceQuotaExceeded(RuntimeError):
    pass


class InMemoryVoiceLimits:
    """Conservative single-process guard; use a shared store before multi-worker deployment."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._active: set[str] = set()
        self._used_seconds: dict[tuple[str, str], int] = {}

    def start(self, identity: str, daily_budget_seconds: int) -> str:
        day = datetime.now(timezone.utc).date().isoformat()
        key = (identity, day)
        with self._lock:
            if identity in self._active:
                raise VoiceQuotaExceeded("A live voice session is already active for this device.")
            if self._used_seconds.get(key, 0) >= daily_budget_seconds:
                raise VoiceQuotaExceeded("The local daily voice budget has been reached.")
            self._active.add(identity)
        return day

    def remaining(self, identity: str, day: str, daily_budget_seconds: int) -> int:
        with self._lock:
            used = self._used_seconds.get((identity, day), 0)
            return max(0, daily_budget_seconds - used)

    def finish(self, identity: str, day: str, elapsed_seconds: int) -> None:
        key = (identity, day)
        with self._lock:
            self._active.discard(identity)
            self._used_seconds[key] = self._used_seconds.get(key, 0) + max(0, elapsed_seconds)


voice_limits = InMemoryVoiceLimits()
