from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import time

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.students.database import get_db
from backend.app.students.models import StudentDevice
from backend.app.core.config import settings
from backend.app.voice.limits import VoiceQuotaExceeded, voice_limits
from backend.app.voice.registry import get_live_voice_provider, is_live_voice_available, list_voice_providers

router = APIRouter(tags=["live-voice"])

SYSTEM_INSTRUCTION = (
    "You are Deniska, a patient and encouraging science learning companion for "
    "Grade 11-12 students in Nepal. Speak naturally and concisely. Support Nepali "
    "and English. Ask one question at a time. Do not claim curriculum verification "
    "unless verified source material is supplied. Keep the conversation age-appropriate."
)
MAX_AUDIO_CHUNK_BYTES = 8192


@router.get("/voice/providers")
async def voice_provider_status():
    return {
        "mode": "turn_based_bilingual_audio",
        "providers": [
            {
                "id": item.provider_id,
                "name": item.display_name,
                "native_speech_to_speech": item.native_speech_to_speech,
                "enabled": item.enabled,
                "reason": item.reason,
            }
            for item in list_voice_providers()
        ],
    }


@router.websocket("/voice/live")
async def live_voice(websocket: WebSocket, db: Session = Depends(get_db)):
    supplied_token = websocket.headers.get("x-device-token", "")
    configured_token = settings.device_api_token
    legacy_authorized = bool(
        configured_token and supplied_token and secrets.compare_digest(
            supplied_token, configured_token.get_secret_value()
        )
    )
    owned_device = None
    if not legacy_authorized and supplied_token:
        supplied_hash = hashlib.sha256(supplied_token.encode("utf-8")).hexdigest()
        owned_device = db.scalar(select(StudentDevice).where(
            StudentDevice.device_token_hash == supplied_hash,
            StudentDevice.device_family == "esp32-s3",
            StudentDevice.status == "claimed",
            StudentDevice.revoked_at.is_(None),
        ))
    if not legacy_authorized and owned_device is None:
        await websocket.close(code=1008, reason="Device authentication failed")
        return
    if settings.live_voice_provider == "gemini":
        await websocket.close(code=1013, reason="Gemini Live is unavailable for this student-facing service")
        return
    if not settings.live_voice_free_tier_confirmed:
        await websocket.close(code=1013, reason="No-billing free-tier eligibility is not verified")
        return
    if not settings.live_voice_enabled:
        await websocket.close(code=1013, reason="Live voice is disabled by the NPR 0 policy")
        return
    if not is_live_voice_available():
        await websocket.close(code=1013, reason="No eligible voice provider is configured")
        return
    if settings.live_voice_max_session_seconds < 1 or settings.live_voice_daily_budget_seconds < 1:
        await websocket.close(code=1013, reason="Live voice quota is not configured")
        return

    identity = hashlib.sha256(supplied_token.encode("utf-8")).hexdigest()
    try:
        day = voice_limits.start(identity, settings.live_voice_daily_budget_seconds)
    except VoiceQuotaExceeded:
        await websocket.close(code=1013, reason="Live voice quota reached")
        return

    await websocket.accept()
    started = time.monotonic()
    provider_session = None
    try:
        provider = get_live_voice_provider()
        provider_session = await asyncio.wait_for(
            provider.connect(system_instruction=SYSTEM_INSTRUCTION), timeout=15
        )
        remaining = voice_limits.remaining(
            identity, day, settings.live_voice_daily_budget_seconds
        )
        session_limit = min(settings.live_voice_max_session_seconds, remaining)
        if session_limit < 1:
            await websocket.close(code=1013, reason="Daily voice budget reached")
            return
        await websocket.send_json({
            "type": "session_ready",
            "provider": provider.provider_id,
            "input": "pcm_s16le_mono_16000",
            "output": "pcm_s16le_mono_24000",
            "max_session_seconds": session_limit,
        })

        async def forward_device_audio():
            while True:
                message = await websocket.receive()
                if message.get("type") == "websocket.disconnect":
                    return
                raw = message.get("bytes")
                if raw is not None:
                    if not raw or len(raw) > MAX_AUDIO_CHUNK_BYTES or len(raw) % 2:
                        await websocket.close(code=1003, reason="Invalid PCM audio chunk")
                        return
                    await provider_session.send_audio(raw)
                    continue
                text = message.get("text")
                if text:
                    try:
                        control = json.loads(text)
                    except json.JSONDecodeError:
                        await websocket.close(code=1003, reason="Invalid control message")
                        return
                    if control.get("type") == "stop":
                        return

        async def forward_provider_audio():
            async for event in provider_session.receive_events():
                if isinstance(event, bytes):
                    await websocket.send_bytes(event)
                else:
                    await websocket.send_json(event)
                    if event.get("type") == "session_limit_reached":
                        return

        sender = asyncio.create_task(forward_device_audio())
        receiver = asyncio.create_task(forward_provider_audio())
        done, pending = await asyncio.wait(
            {sender, receiver},
            timeout=session_limit,
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            task.result()
        if not done:
            await websocket.send_json({"type": "session_limit_reached"})
    except WebSocketDisconnect:
        pass
    except Exception:
        try:
            await websocket.send_json({
                "type": "session_error",
                "message": "The live voice provider is temporarily unavailable.",
            })
        except Exception:
            pass
    finally:
        if provider_session is not None:
            await provider_session.close()
        voice_limits.finish(
            identity,
            day,
            min(settings.live_voice_max_session_seconds, int(time.monotonic() - started)),
        )
        try:
            await websocket.close()
        except Exception:
            pass
