import asyncio
import base64
import sqlite3
import time
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.app.admin.auth import require_admin_session
from backend.app.core.admin_store import AdminStore
from backend.app.core.config import settings
from backend.app.api.routes.devices import require_device_token
from backend.app.students.database import get_db
from backend.app.students.models import StudentAccount, StudentDevice
from backend.app.students.security import get_current_student
from backend.app.providers.openai_compatible import (
    ProviderConfigurationError,
    ProviderRequestError,
)
from backend.app.providers.registry import get_provider

router = APIRouter(tags=["camera"])

MAX_IMAGE_BYTES = 3 * 1024 * 1024
IMAGE_SIGNATURES = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}


class CameraAnalysisResponse(BaseModel):
    status: str = "analyzed"
    analysis: str
    image_retained: bool = False
    curriculum_verified: bool = False


@router.post(
    "/device/camera/analyze",
    response_model=CameraAnalysisResponse,
    dependencies=[Depends(require_device_token)],
)
async def analyze_camera_image(
    file: UploadFile = File(...),
    question: str = Form(default="कृपया यस तस्बिरमा के देखिन्छ भनेर वर्णन गर्नुहोस् र विज्ञान विषयसँग सम्बन्धित कुरा विद्यार्थीलाई बुझाउनुहोस्।"),
    language: str = Form(default="ne"),
):
    """Analyze one explicitly uploaded image; image bytes are never persisted."""
    if file.content_type not in IMAGE_SIGNATURES:
        await file.close()
        raise HTTPException(415, "Upload a JPEG, PNG, or WebP image.")

    image_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()
    if not image_bytes:
        raise HTTPException(400, "The uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "The image exceeds the 3 MB upload limit.")
    if not IMAGE_SIGNATURES[file.content_type](image_bytes):
        raise HTTPException(415, "The image content does not match its declared type.")

    prompt = question.strip()
    if not prompt or len(prompt) > 2000:
        raise HTTPException(422, "Question must contain 1–2000 characters.")
    if language not in {"ne", "en", "mixed"}:
        raise HTTPException(422, "Language must be ne, en, or mixed.")

    # AdminStore is SQLite-backed for local development. On serverless hosts its
    # filesystem may be read-only or ephemeral, so environment configuration is
    # the safe fallback for camera analysis.
    defaults = {
        "provider": settings.ai_provider,
        "model": settings.ai_model or "",
        "base_url": settings.ai_base_url or "",
    }
    try:
        config = AdminStore().read_settings(defaults)
    except (OSError, sqlite3.Error):
        config = defaults

    try:
        provider = get_provider(
            config.get("provider", defaults["provider"]),
            model=config.get("model", defaults["model"]),
            base_url=config.get("base_url", defaults["base_url"]),
        )
        system_prompt = (
            "You are Deniska, a careful Grade 11–12 Science (विज्ञान) learning companion. "
            "Analyze the supplied image only for educational purposes. Describe "
            "what is clearly visible, distinguish observations from uncertain "
            "inferences, and never invent unreadable text or details. If the image "
            "is a diagram, explain its parts and relationships. If it is a page, "
            "transcribe only legible text and explain it. Do not claim Nepal CDC "
            "curriculum verification unless verified source passages are supplied. "
            f"Respond in language code: {language}."
        )
        answer = await provider.generate(
            system_prompt=system_prompt,
            user_message=prompt,
            image_data=base64.b64encode(image_bytes).decode("ascii"),
            image_mime_type=file.content_type,
            max_output_tokens=1000,
        )
    except ProviderConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ProviderRequestError as exc:
        raise HTTPException(502, str(exc)) from exc

    # Do not write image bytes to disk, SQLite, logs, or a public object store.
    return CameraAnalysisResponse(analysis=answer)


@router.get(
    "/admin/camera/capabilities",
    dependencies=[Depends(require_admin_session)],
)
async def camera_capabilities():
    return {
        "upload_analysis": True,
        "max_image_bytes": MAX_IMAGE_BYTES,
        "supported_types": list(IMAGE_SIGNATURES),
        "image_retention": "none",
        "streaming": "device-local-mjpeg; server relay not enabled",
    }


# Live-only relay: one latest JPEG frame per camera, held in process RAM only.
# No frame is written to disk, SQLite, logs, or object storage.
MAX_STREAM_FRAME_BYTES = 512 * 1024
LIVE_FRAME_TTL_SECONDS = 8
_live_camera_frames: dict[str, tuple[float, bytes]] = {}


@router.post(
    "/device/camera/frame",
    dependencies=[Depends(require_device_token)],
)
async def camera_frame_ingest(
    device_id: str = Form(..., min_length=3, max_length=64),
    file: UploadFile = File(...),
):
    """Accept one JPEG frame for immediate in-memory live relay; never persist it."""
    import re

    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", device_id):
        await file.close()
        raise HTTPException(422, "Invalid camera device ID.")
    if file.content_type != "image/jpeg":
        await file.close()
        raise HTTPException(415, "Camera frames must be JPEG.")
    frame = await file.read(MAX_STREAM_FRAME_BYTES + 1)
    await file.close()
    if not frame:
        raise HTTPException(400, "Empty camera frame.")
    if len(frame) > MAX_STREAM_FRAME_BYTES:
        raise HTTPException(413, "Camera frame exceeds the 512 KB limit.")
    if not frame.startswith(b"\xff\xd8\xff"):
        raise HTTPException(415, "Frame content is not a valid JPEG.")
    _live_camera_frames[device_id] = (time.monotonic(), frame)
    return {"status": "relayed", "device_id": device_id, "bytes": len(frame), "retained": False}


@router.get(
    "/admin/camera/live/{device_id}",
    dependencies=[Depends(require_admin_session)],
)
async def camera_live_relay(device_id: str):
    """Relay the latest camera frames as MJPEG; clients receive no stored recording."""
    import re

    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", device_id):
        raise HTTPException(422, "Invalid camera device ID.")

    async def frames():
        boundary = b"--deniska-frame\r\n"
        last_sent = 0.0
        disconnected_at = time.monotonic()
        while True:
            item = _live_camera_frames.get(device_id)
            now = time.monotonic()
            if item and now - item[0] <= LIVE_FRAME_TTL_SECONDS:
                timestamp, jpeg = item
                if timestamp != last_sent:
                    last_sent = timestamp
                    disconnected_at = now
                    yield (
                        boundary
                        + b"Content-Type: image/jpeg\r\n"
                        + f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii")
                        + jpeg
                        + b"\r\n"
                    )
            elif now - disconnected_at > LIVE_FRAME_TTL_SECONDS:
                yield b"--deniska-frame\r\nContent-Type: text/plain\r\n\r\nwaiting for camera\r\n"
                disconnected_at = now
            await asyncio.sleep(0.1)

    return StreamingResponse(
        frames(),
        media_type="multipart/x-mixed-replace; boundary=deniska-frame",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/admin/camera/live-status/{device_id}",
    dependencies=[Depends(require_admin_session)],
)
async def camera_live_status(device_id: str):
    item = _live_camera_frames.get(device_id)
    age = time.monotonic() - item[0] if item else None
    online = age is not None and age <= LIVE_FRAME_TTL_SECONDS
    return {
        "device_id": device_id,
        "online": online,
        "last_frame_age_seconds": round(age, 2) if age is not None else None,
        "media_retention": "none",
        "storage": "volatile_process_memory_latest_frame_only",
    }


@router.get("/student/devices/{device_id}/camera/live")
async def student_camera_live(
    device_id: UUID,
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Stream only the signed-in student's paired camera's latest transient JPEG frames."""
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == str(device_id),
        StudentDevice.user_id == student.id,
        StudentDevice.device_family == "esp32-s3",
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    if device is None:
        raise HTTPException(404, "Paired camera device not found.")

    async def frames():
        boundary = b"--deniska-frame\r\n"
        last_sent = 0.0
        disconnected_at = time.monotonic()
        while True:
            item = _live_camera_frames.get(device.id)
            now = time.monotonic()
            if item and now - item[0] <= LIVE_FRAME_TTL_SECONDS:
                timestamp, jpeg = item
                if timestamp != last_sent:
                    last_sent = timestamp
                    disconnected_at = now
                    yield (
                        boundary
                        + b"Content-Type: image/jpeg\r\n"
                        + f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii")
                        + jpeg
                        + b"\r\n"
                    )
            elif now - disconnected_at > LIVE_FRAME_TTL_SECONDS:
                yield b"--deniska-frame\r\nContent-Type: text/plain\r\n\r\nwaiting for camera\r\n"
                disconnected_at = now
            await asyncio.sleep(0.1)

    return StreamingResponse(
        frames(),
        media_type="multipart/x-mixed-replace; boundary=deniska-frame",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/device/camera/live-frame")
async def camera_live_frame_ingest(
    request: Request,
    device_id: str = Header(..., alias="X-Device-ID", min_length=3, max_length=64),
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
    camera_id: str = Header(default="deniska-cam", alias="X-Camera-ID", min_length=3, max_length=64),
    db: Session = Depends(get_db),
):
    """Accept one transient JPEG frame from the paired ESP32-CAM using its owner's device token."""
    import hashlib
    import json
    import re
    from datetime import datetime, timezone

    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", device_id):
        raise HTTPException(422, "Invalid parent device ID.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", camera_id):
        raise HTTPException(422, "Invalid camera ID.")
    if not x_device_token:
        raise HTTPException(401, "Device credentials are required.")
    supplied_hash = hashlib.sha256(x_device_token.encode("utf-8")).hexdigest()
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == device_id,
        StudentDevice.device_token_hash == supplied_hash,
        StudentDevice.device_family == "esp32-s3",
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    if device is None:
        raise HTTPException(401, "Invalid or revoked device credentials.")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "image/jpeg":
        raise HTTPException(415, "Camera frames must use image/jpeg.")
    frame_parts = bytearray()
    async for chunk in request.stream():
        if len(frame_parts) + len(chunk) > MAX_STREAM_FRAME_BYTES:
            raise HTTPException(413, "Camera frame exceeds the 512 KB limit.")
        frame_parts.extend(chunk)
    frame = bytes(frame_parts)
    if not frame:
        raise HTTPException(400, "Empty camera frame.")
    if len(frame) > MAX_STREAM_FRAME_BYTES:
        raise HTTPException(413, "Camera frame exceeds the 512 KB limit.")
    if len(frame) < 3 or frame[0] != 255 or frame[1] != 216 or frame[2] != 255:
        raise HTTPException(415, f"Frame content is not a valid JPEG (prefix={frame[:3].hex()}).")
    _live_camera_frames[device_id] = (time.monotonic(), frame)
    try:
        health = json.loads(device.hardware_status_json or "{}")
    except (ValueError, TypeError):
        health = {}
    health["camera"] = "streaming"
    health["camera_id"] = camera_id
    device.hardware_status_json = json.dumps(health, separators=(",", ":"))
    device.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "relayed", "device_id": device_id, "camera_id": camera_id, "bytes": len(frame), "retained": False}
