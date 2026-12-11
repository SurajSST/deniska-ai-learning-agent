import secrets
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.admin.auth import require_admin_session
from backend.app.core.config import settings
from backend.app.core.device_store import DeviceStore
from backend.app.voice.registry import is_live_voice_available

router = APIRouter(tags=["devices"])


class DeviceHeartbeat(BaseModel):
    device_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{2,63}$")
    request_id: UUID
    firmware_version: str = Field(min_length=1, max_length=40)
    wifi_rssi: int = Field(ge=-127, le=0)
    microphone_status: Literal["ready", "standby", "error", "disabled", "unknown"] = "unknown"
    speaker_status: Literal["ready", "standby", "error", "disabled", "unknown"] = "unknown"
    camera_status: Literal["streaming", "ready", "offline", "error", "disabled", "unknown"] = "unknown"
    camera_enabled: bool = False
    camera_server_connected: bool = False
    audio_stream_status: Literal["sending", "receiving", "connecting", "idle", "error", "unknown"] = "unknown"


class DeviceHeartbeatResponse(BaseModel):
    status: Literal["accepted"] = "accepted"
    device_id: str
    server_time: datetime


def require_device_token(
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
) -> None:
    configured = settings.device_api_token
    if configured is None or not configured.get_secret_value():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Device API is not configured on this server.",
        )
    if not x_device_token or not secrets.compare_digest(
        x_device_token, configured.get_secret_value()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device credentials.",
        )


@router.post(
    "/device/heartbeat",
    response_model=DeviceHeartbeatResponse,
    deprecated=True,
    dependencies=[Depends(require_device_token)],
)
def device_heartbeat(payload: DeviceHeartbeat):
    DeviceStore().record_heartbeat(
        device_id=payload.device_id,
        firmware_version=payload.firmware_version,
        wifi_rssi=payload.wifi_rssi,
        request_id=str(payload.request_id),
    )
    return DeviceHeartbeatResponse(
        device_id=payload.device_id,
        server_time=datetime.now(timezone.utc),
    )


@router.get(
    "/admin/devices",
    dependencies=[Depends(require_admin_session)],
)
def list_device_status():
    return {"devices": DeviceStore().list_devices()}


# Student-owned device registration and one-time provisioning
import hashlib
import json
import time

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.students.database import get_db
from backend.app.students.models import StudentAccount, StudentDevice, StudentDeviceCommand
from backend.app.students.security import get_current_student, require_student_csrf


class DeviceClaimSessionRequest(BaseModel):
    display_name: str = Field(default="Deniska AI Assistant", min_length=2, max_length=80)


class DeviceClaimRequest(BaseModel):
    device_id: UUID
    pairing_code: str = Field(min_length=32, max_length=128)
    firmware_version: str = Field(default="", max_length=40)


class OwnedDeviceHeartbeat(BaseModel):
    device_id: UUID
    firmware_version: str = Field(min_length=1, max_length=40)
    wifi_rssi: int = Field(ge=-127, le=0)
    microphone_status: Literal["ready", "standby", "error", "disabled", "unknown"] = "unknown"
    speaker_status: Literal["ready", "standby", "error", "disabled", "unknown"] = "unknown"
    camera_status: Literal["streaming", "ready", "offline", "error", "disabled", "unknown"] = "unknown"
    camera_enabled: bool = False
    camera_server_connected: bool = False
    audio_stream_status: Literal["sending", "receiving", "connecting", "idle", "error", "unknown"] = "unknown"


def _owned_device_payload(device: StudentDevice) -> dict:
    now = datetime.now(timezone.utc)
    last_seen = device.last_seen_at
    online = bool(last_seen and (now - last_seen.replace(tzinfo=timezone.utc) if last_seen.tzinfo is None else now - last_seen).total_seconds() <= 90)
    try:
        modules = json.loads(device.modules_json)
    except (ValueError, TypeError):
        modules = []
    try:
        hardware_status = json.loads(device.hardware_status_json or "{}")
    except (ValueError, TypeError):
        hardware_status = {}
    return {
        "id": device.id,
        "display_name": device.display_name,
        "device_family": device.device_family,
        "status": device.status,
        "online": online,
        "firmware_version": device.firmware_version,
        "wifi_rssi": device.wifi_rssi,
        "hostname": device.hostname,
        "uptime_seconds": device.uptime_seconds,
        "modules": modules,
        "hardware_status": hardware_status,
        "created_at": device.created_at.isoformat() if device.created_at else None,
        "claimed_at": device.claimed_at.isoformat() if device.claimed_at else None,
        "last_seen_at": last_seen.isoformat() if last_seen else None,
    }


@router.post("/student/devices/claim-session", status_code=201, deprecated=True)
def create_device_claim_session(
    payload: DeviceClaimSessionRequest,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    """Create a short-lived pairing code. The raw code is returned once only."""
    now = int(time.time())
    existing = db.scalar(select(StudentDevice).where(StudentDevice.user_id == student.id))
    if existing and existing.status == "claimed" and existing.revoked_at is None:
        raise HTTPException(409, "This student account already has a registered Deniska device.")
    if existing:
        db.delete(existing)
        db.flush()

    device_id = str(UUID(int=secrets.randbits(128), version=4))
    pairing_code = secrets.token_urlsafe(32)
    expires_at = now + 600
    device = StudentDevice(
        id=device_id,
        user_id=student.id,
        display_name=payload.display_name.strip(),
        status="pending",
        pairing_code_hash=hashlib.sha256(pairing_code.encode("utf-8")).hexdigest(),
        pairing_expires_at=expires_at,
    )
    db.add(device)
    db.commit()
    return {
        "device_id": device_id,
        "pairing_code": pairing_code,
        "expires_at": expires_at,
        "expires_in_seconds": 600,
        "transport": "local_network_setup_pending",
        "fallback": "manual_raspberry_pi_os_setup",
        "note": "The Pi-local setup client is not implemented yet. Do not attempt BLE or captive-portal provisioning. Keep this one-time code private.",
    }


@router.post("/device/claim", deprecated=True)
def claim_device(payload: DeviceClaimRequest, db: Session = Depends(get_db)):
    """Legacy account claim exchange retained for compatibility; not the Pi OS setup flow."""
    device = db.scalar(select(StudentDevice).where(StudentDevice.id == str(payload.device_id)))
    now = int(time.time())
    if (
        device is None
        or device.status != "pending"
        or device.revoked_at is not None
        or device.pairing_expires_at is None
        or device.pairing_expires_at < now
        or not device.pairing_code_hash
    ):
        raise HTTPException(400, "The pairing session is invalid or expired.")
    supplied_hash = hashlib.sha256(payload.pairing_code.encode("utf-8")).hexdigest()
    if not secrets.compare_digest(supplied_hash, device.pairing_code_hash):
        raise HTTPException(401, "The pairing code is incorrect.")
    device_token = secrets.token_urlsafe(48)
    device.device_token_hash = hashlib.sha256(device_token.encode("utf-8")).hexdigest()
    device.pairing_code_hash = None
    device.pairing_expires_at = None
    device.status = "claimed"
    device.firmware_version = payload.firmware_version
    device.claimed_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "device_id": device.id,
        "device_token": device_token,
        "token_type": "Bearer",
        "status": "claimed",
        "note": "Legacy device credential exchange. Pi-local credential storage and account linking are not yet implemented.",
    }


@router.get("/student/devices")
def list_student_devices(
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    devices = db.scalars(
        select(StudentDevice).where(StudentDevice.user_id == student.id).order_by(StudentDevice.created_at.desc())
    ).all()
    return {"devices": [_owned_device_payload(device) for device in devices]}


@router.delete("/student/devices/{device_id}")
def revoke_student_device(
    device_id: UUID,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == str(device_id),
        StudentDevice.user_id == student.id,
    ))
    if device is None:
        raise HTTPException(404, "Device not found.")
    device.status = "revoked"
    device.revoked_at = datetime.now(timezone.utc)
    device.device_token_hash = None
    device.pairing_code_hash = None
    device.pairing_expires_at = None
    db.commit()
    return {"ok": True, "device_id": device.id, "status": "revoked"}


@router.post("/device/owned/heartbeat", response_model=DeviceHeartbeatResponse, deprecated=True)
def owned_device_heartbeat(
    payload: OwnedDeviceHeartbeat,
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
):
    if not x_device_token:
        raise HTTPException(401, "Device credentials are required.")
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == str(payload.device_id),
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    supplied_hash = hashlib.sha256(x_device_token.encode("utf-8")).hexdigest()
    if device is None or not device.device_token_hash or not secrets.compare_digest(
        supplied_hash, device.device_token_hash
    ):
        raise HTTPException(401, "Invalid or revoked device credentials.")
    device.firmware_version = payload.firmware_version
    device.wifi_rssi = payload.wifi_rssi
    try:
        health = json.loads(device.hardware_status_json or "{}")
    except (ValueError, TypeError):
        health = {}
    health.update({
        "microphone": payload.microphone_status,
        "speaker": payload.speaker_status,
        "camera": payload.camera_status,
        "camera_enabled": payload.camera_enabled,
        "camera_server_connected": payload.camera_server_connected,
        "audio_stream": payload.audio_stream_status,
    })
    device.hardware_status_json = json.dumps(health, separators=(",", ":"))
    device.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return DeviceHeartbeatResponse(
        device_id=str(device.id),
        server_time=datetime.now(timezone.utc),
    )

# Raspberry Pi account pairing (current flow). Legacy ESP provisioning routes above
# remain deprecated for compatibility with historical clients.
class PiPairingSessionRequest(BaseModel):
    display_name: str = Field(default="Deniska AI Assistant", min_length=2, max_length=80)
    device_family: Literal["esp32-s3", "raspberry-pi-4"] = "raspberry-pi-4"


class PiPairRequest(BaseModel):
    device_id: UUID
    pairing_code: str = Field(min_length=32, max_length=128)
    software_version: str = Field(default="0.1.0", min_length=1, max_length=40)


class OwnedPiHeartbeat(BaseModel):
    device_id: UUID
    software_version: str = Field(min_length=1, max_length=40)
    hostname: str = Field(default="deniska-pi", min_length=1, max_length=63)
    uptime_seconds: int = Field(ge=0, le=31_536_000)
    wifi_rssi: int | None = Field(default=None, ge=-127, le=0)


def _require_owned_pi_token(
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
) -> StudentDevice:
    token = x_device_token or ""
    if not token and authorization:
        scheme, separator, bearer = authorization.partition(" ")
        if separator and scheme.lower() == "bearer":
            token = bearer.strip()
    if not token:
        raise HTTPException(status_code=401, detail="Device credentials are required.")
    supplied_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.device_token_hash == supplied_hash,
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    if device is None:
        raise HTTPException(status_code=401, detail="Invalid or revoked device credentials.")
    return device


@router.post("/student/devices/pairing", status_code=201)
def create_pi_pairing_session(
    payload: PiPairingSessionRequest,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    """Issue a short-lived, single-use authorization for a supported Deniska device over encrypted BLE."""
    display_name = " ".join(payload.display_name.split())
    if len(display_name) < 2:
        raise HTTPException(status_code=422, detail="Device name must contain at least two characters.")

    now = int(time.time())
    existing = db.scalar(select(StudentDevice).where(StudentDevice.user_id == student.id))
    if existing and existing.status == "claimed" and existing.revoked_at is None:
        raise HTTPException(status_code=409, detail="This account already has a registered Deniska device.")
    if existing:
        db.delete(existing)
        db.flush()

    device_id = str(UUID(int=secrets.randbits(128), version=4))
    pairing_code = secrets.token_urlsafe(32)
    expires_at = now + 600
    device = StudentDevice(
        id=device_id,
        user_id=student.id,
        display_name=display_name,
        device_family=payload.device_family,
        status="pending",
        pairing_code_hash=hashlib.sha256(pairing_code.encode("utf-8")).hexdigest(),
        pairing_expires_at=expires_at,
        modules_json=(
            '["esp32_s3","wifi","ble","i2s_audio"]'
            if payload.device_family == "esp32-s3"
            else '["raspberry_pi_4","camera_csi","audio","dual_i2c_lcd","joystick"]'
        ),
    )
    db.add(device)
    db.commit()
    return {
        "device_id": device_id,
        "pairing_code": pairing_code,
        "expires_at": expires_at,
        "expires_in_seconds": 600,
        "device_family": payload.device_family,
        "transport": "ble_encrypted_write",
        "instructions": "The signed-in setup page sends this one-time authorization directly to the selected Deniska device over encrypted BLE. Never display or type it manually.",
    }


@router.post("/device/pair")
def pair_raspberry_pi(payload: PiPairRequest, db: Session = Depends(get_db)):
    """Exchange a one-time pairing code for a device-specific credential."""
    device = db.scalar(select(StudentDevice).where(StudentDevice.id == str(payload.device_id)))
    now = int(time.time())
    if (
        device is None
        or device.device_family not in {"raspberry-pi-4", "esp32-s3"}
        or device.status != "pending"
        or device.revoked_at is not None
        or device.pairing_expires_at is None
        or device.pairing_expires_at <= now
        or not device.pairing_code_hash
    ):
        raise HTTPException(status_code=400, detail="The pairing session is invalid or expired.")

    supplied_hash = hashlib.sha256(payload.pairing_code.encode("utf-8")).hexdigest()
    if not secrets.compare_digest(supplied_hash, device.pairing_code_hash):
        raise HTTPException(status_code=401, detail="The pairing code is incorrect.")

    device_token = secrets.token_urlsafe(48)
    device.device_token_hash = hashlib.sha256(device_token.encode("utf-8")).hexdigest()
    device.pairing_code_hash = None
    device.pairing_expires_at = None
    device.status = "claimed"
    device.firmware_version = payload.software_version
    device.claimed_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "device_id": device.id,
        "device_token": device_token,
        "token_type": "Bearer",
        "status": "claimed",
    }


@router.post("/device/pi/owned/heartbeat", response_model=DeviceHeartbeatResponse)
def owned_pi_runtime_heartbeat(
    payload: OwnedPiHeartbeat,
    device: StudentDevice = Depends(_require_owned_pi_token),
    db: Session = Depends(get_db),
):
    if str(payload.device_id) != device.id:
        raise HTTPException(status_code=403, detail="This credential does not belong to the requested device.")
    device.firmware_version = payload.software_version
    device.hostname = payload.hostname
    device.uptime_seconds = payload.uptime_seconds
    if payload.wifi_rssi is not None:
        device.wifi_rssi = payload.wifi_rssi
    device.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return DeviceHeartbeatResponse(device_id=device.id)


@router.get("/device/pi/owned/capabilities")
def owned_pi_hardware_capabilities(
    device: StudentDevice = Depends(_require_owned_pi_token),
):
    return {
        "device_id": device.id,
        "platform": "raspberry_pi_4",
        "controller": "Raspberry Pi 4 Model B",
        "hardware": {
            "camera_csi": "planned",
            "lcd_i2c_1": "planned",
            "lcd_i2c_2": "planned",
            "joystick_ky023_adc": "planned",
            "microphone_max9814_adc": "planned",
            "audio_lm386": "planned",
            "servo_mg996r": "disabled_until_safety_verified",
        },
    }


class DeviceSessionRequest(BaseModel):
    active: bool


@router.post("/student/devices/{device_id}/session")
def set_student_device_session(
    device_id: UUID,
    payload: DeviceSessionRequest,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == str(device_id),
        StudentDevice.user_id == student.id,
        StudentDevice.device_family == "esp32-s3",
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    if device is None:
        raise HTTPException(404, "Paired ESP32-S3 device not found.")
    if payload.active and not is_live_voice_available():
        raise HTTPException(503, "Live voice is not available yet; no eligible provider is enabled.")
    try:
        health = json.loads(device.hardware_status_json or "{}")
    except (ValueError, TypeError):
        health = {}
    health["session_active"] = payload.active
    device.hardware_status_json = json.dumps(health, separators=(",", ":"))
    db.commit()
    return {"device_id": device.id, "session_active": payload.active}


@router.get("/device/owned/session-state")
def get_owned_device_session_state(
    device: StudentDevice = Depends(_require_owned_pi_token),
):
    try:
        health = json.loads(device.hardware_status_json or "{}")
    except (ValueError, TypeError):
        health = {}
    return {
        "device_id": device.id,
        "session_active": bool(health.get("session_active", False)),
    }


# Authenticated server-to-device command queue (ESP32-S3 only).
class StudentDeviceCommandRequest(BaseModel):
    command: Literal["get_status", "start_voice", "stop_voice", "lcd_message", "camera_start", "camera_stop", "camera_status"]
    payload: dict = Field(default_factory=dict)


class DeviceCommandAck(BaseModel):
    status: Literal["completed", "failed"]
    result: dict = Field(default_factory=dict)


def _validate_command_payload(command: str, payload: dict) -> dict:
    if command == "lcd_message":
        if set(payload) - {"line1", "line2"}:
            raise HTTPException(422, "LCD payload accepts only line1 and line2.")
        clean = {}
        for key in ("line1", "line2"):
            value = payload.get(key, "")
            if not isinstance(value, str) or len(value) > 80:
                raise HTTPException(422, "LCD lines must be text of at most 80 characters.")
            clean[key] = value
        return clean
    if payload:
        raise HTTPException(422, "This command does not accept a payload.")
    return {}


@router.post("/student/devices/{device_id}/commands", status_code=201)
def queue_student_device_command(
    device_id: UUID,
    payload: StudentDeviceCommandRequest,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == str(device_id),
        StudentDevice.user_id == student.id,
        StudentDevice.device_family == "esp32-s3",
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    if device is None:
        raise HTTPException(404, "Paired ESP32-S3 device not found.")
    safe_payload = _validate_command_payload(payload.command, payload.payload)
    if payload.command == "start_voice" and not is_live_voice_available():
        raise HTTPException(503, "Live voice is not available yet; no eligible provider is enabled.")
    if payload.command in {"start_voice", "stop_voice"}:
        try:
            health = json.loads(device.hardware_status_json or "{}")
        except (ValueError, TypeError):
            health = {}
        health["session_active"] = payload.command == "start_voice"
        device.hardware_status_json = json.dumps(health, separators=(",", ":"))
    elif payload.command in {"camera_start", "camera_stop"}:
        try:
            health = json.loads(device.hardware_status_json or "{}")
        except (ValueError, TypeError):
            health = {}
        health["camera_requested"] = payload.command == "camera_start"
        device.hardware_status_json = json.dumps(health, separators=(",", ":"))
    command = StudentDeviceCommand(
        device_id=device.id,
        command=payload.command,
        payload_json=json.dumps(safe_payload, separators=(",", ":")),
        status="queued",
    )
    db.add(command)
    db.commit()
    return {
        "command_id": command.id,
        "device_id": device.id,
        "command": command.command,
        "status": command.status,
        "created_at": command.created_at.isoformat() if command.created_at else None,
    }


@router.get("/device/owned/commands")
def poll_owned_device_commands(
    device: StudentDevice = Depends(_require_owned_pi_token),
    db: Session = Depends(get_db),
):
    if device.device_family != "esp32-s3":
        raise HTTPException(403, "Remote commands are currently enabled only for ESP32-S3.")
    commands = db.scalars(
        select(StudentDeviceCommand)
        .where(
            StudentDeviceCommand.device_id == device.id,
            StudentDeviceCommand.status == "queued",
        )
        .order_by(StudentDeviceCommand.created_at.asc())
        .limit(5)
    ).all()
    result = []
    for item in commands:
        try:
            command_payload = json.loads(item.payload_json or "{}")
        except (ValueError, TypeError):
            command_payload = {}
        result.append({
            "command_id": item.id,
            "command": item.command,
            "payload": command_payload,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        })
    return {"device_id": device.id, "commands": result}


@router.post("/device/owned/commands/{command_id}/ack")
def acknowledge_owned_device_command(
    command_id: UUID,
    payload: DeviceCommandAck,
    device: StudentDevice = Depends(_require_owned_pi_token),
    db: Session = Depends(get_db),
):
    if device.device_family != "esp32-s3":
        raise HTTPException(403, "Remote commands are currently enabled only for ESP32-S3.")
    command = db.scalar(select(StudentDeviceCommand).where(
        StudentDeviceCommand.id == str(command_id),
        StudentDeviceCommand.device_id == device.id,
    ))
    if command is None:
        raise HTTPException(404, "Command not found for this device.")
    if command.status != "queued":
        raise HTTPException(409, "This command has already been acknowledged.")
    safe_result = payload.result
    if len(json.dumps(safe_result, separators=(",", ":"))) > 1000:
        raise HTTPException(422, "Command result is too large.")
    command.status = payload.status
    command.result_json = json.dumps(safe_result, separators=(",", ":"))
    command.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"command_id": command.id, "status": command.status}


@router.get("/student/devices/{device_id}/commands/{command_id}")
def get_student_device_command_status(
    device_id: UUID,
    command_id: UUID,
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Return the result of a device command only to the student who owns the device."""
    device = db.scalar(select(StudentDevice).where(
        StudentDevice.id == str(device_id),
        StudentDevice.user_id == student.id,
        StudentDevice.device_family == "esp32-s3",
        StudentDevice.status == "claimed",
        StudentDevice.revoked_at.is_(None),
    ))
    if device is None:
        raise HTTPException(404, "Paired ESP32-S3 device not found.")
    command = db.scalar(select(StudentDeviceCommand).where(
        StudentDeviceCommand.id == str(command_id),
        StudentDeviceCommand.device_id == device.id,
    ))
    if command is None:
        raise HTTPException(404, "Command not found for this device.")
    try:
        result = json.loads(command.result_json or "{}")
    except (ValueError, TypeError):
        result = {}
    return {
        "command_id": command.id,
        "command": command.command,
        "status": command.status,
        "result": result,
        "created_at": command.created_at.isoformat() if command.created_at else None,
        "completed_at": command.completed_at.isoformat() if command.completed_at else None,
    }
