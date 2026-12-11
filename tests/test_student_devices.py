from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base


def _register(client, email):
    response = client.post("/api/v1/student/auth/register", json={
        "email": email,
        "password": "StrongStudyPassword2026!",
        "display_name": "Device Learner",
        "grade": "Grade 11 Science",
        "subjects": ["Physics", "Chemistry"],
        "hours": 2,
    })
    assert response.status_code == 200, response.text
    return response.json()


def _client_with_test_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    return engine


def test_student_can_claim_one_device_and_receive_single_use_device_token():
    engine = _client_with_test_db()
    try:
        with TestClient(app) as client:
            auth = _register(client, "device-owner@example.com")
            csrf = {"X-CSRF-Token": auth["csrf_token"]}
            claim = client.post("/api/v1/student/devices/claim-session", json={
                "display_name": "My Deniska Assistant"
            }, headers=csrf)
            assert claim.status_code == 201, claim.text
            session = claim.json()
            # This deprecated endpoint is intentionally not the current BLE flow.
            assert session["transport"] == "local_network_setup_pending"
            assert session["fallback"] == "manual_raspberry_pi_os_setup"
            assert "not implemented yet" in session["note"]

            claimed = client.post("/api/v1/device/claim", json={
                "device_id": session["device_id"],
                "pairing_code": session["pairing_code"],
                "firmware_version": "0.2.0",
            })
            assert claimed.status_code == 200, claimed.text
            token = claimed.json()["device_token"]
            assert token

            replay = client.post("/api/v1/device/claim", json={
                "device_id": session["device_id"],
                "pairing_code": session["pairing_code"],
            })
            assert replay.status_code == 400

            heartbeat = client.post("/api/v1/device/owned/heartbeat", headers={
                "X-Device-Token": token
            }, json={
                "device_id": session["device_id"],
                "firmware_version": "0.2.0",
                "wifi_rssi": -54,
            })
            assert heartbeat.status_code == 200, heartbeat.text

            # Exactly what the S3 firmware reports while its audio path is idle.
            firmware_heartbeat = client.post("/api/v1/device/owned/heartbeat", headers={
                "X-Device-Token": token
            }, json={
                "device_id": session["device_id"],
                "firmware_version": "0.2.0",
                "wifi_rssi": -54,
                "microphone_status": "standby",
                "speaker_status": "standby",
                "camera_status": "unknown",
                "audio_stream_status": "connecting",
            })
            assert firmware_heartbeat.status_code == 200, firmware_heartbeat.text

            listed = client.get("/api/v1/student/devices")
            assert listed.status_code == 200
            device = listed.json()["devices"][0]
            assert device["id"] == session["device_id"]
            assert device["display_name"] == "My Deniska Assistant"
            assert device["status"] == "claimed"
            assert device["firmware_version"] == "0.2.0"
            assert "device_token" not in device
            assert "pairing_code" not in device
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_student_cannot_claim_more_than_one_device_and_cannot_see_other_owner_device():
    engine = _client_with_test_db()
    try:
        with TestClient(app) as client:
            first = _register(client, "first-owner@example.com")
            first_claim = client.post("/api/v1/student/devices/claim-session", json={},
                headers={"X-CSRF-Token": first["csrf_token"]})
            assert first_claim.status_code == 201

            second = _register(client, "second-owner@example.com")
            second_claim = client.post("/api/v1/student/devices/claim-session", json={},
                headers={"X-CSRF-Token": second["csrf_token"]})
            assert second_claim.status_code == 201

            first_client_devices = client.get("/api/v1/student/devices")
            assert first_client_devices.status_code == 200
            assert len(first_client_devices.json()["devices"]) == 1
            assert first_client_devices.json()["devices"][0]["id"] == second_claim.json()["device_id"]

            first_claimed = client.post("/api/v1/device/claim", json={
                "device_id": first_claim.json()["device_id"],
                "pairing_code": first_claim.json()["pairing_code"],
            })
            assert first_claimed.status_code == 200

            second_claimed = client.post("/api/v1/device/claim", json={
                "device_id": second_claim.json()["device_id"],
                "pairing_code": second_claim.json()["pairing_code"],
            })
            assert second_claimed.status_code == 200

            # The second login replaced the cookie in this shared test client.
            second_list = client.get("/api/v1/student/devices")
            assert second_list.status_code == 200
            assert len(second_list.json()["devices"]) == 1
            assert second_list.json()["devices"][0]["id"] == second_claim.json()["device_id"]
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_device_token_is_rejected_after_student_revokes_device():
    engine = _client_with_test_db()
    try:
        with TestClient(app) as client:
            auth = _register(client, "revoke-owner@example.com")
            headers = {"X-CSRF-Token": auth["csrf_token"]}
            session = client.post("/api/v1/student/devices/claim-session", json={}, headers=headers).json()
            claim = client.post("/api/v1/device/claim", json={
                "device_id": session["device_id"],
                "pairing_code": session["pairing_code"],
            }).json()
            revoked = client.delete(
                f"/api/v1/student/devices/{session['device_id']}", headers=headers
            )
            assert revoked.status_code == 200
            heartbeat = client.post("/api/v1/device/owned/heartbeat", headers={
                "X-Device-Token": claim["device_token"]
            }, json={
                "device_id": session["device_id"],
                "firmware_version": "0.2.0",
                "wifi_rssi": -60,
            })
            assert heartbeat.status_code == 401
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()

def test_student_can_pair_esp32_s3_over_encrypted_ble_and_register(monkeypatch):
    from pydantic import SecretStr
    from backend.app.core.config import settings

    engine = _client_with_test_db()
    try:
        with TestClient(app) as client:
            auth = _register(client, "s3-owner@example.com")
            headers = {"X-CSRF-Token": auth["csrf_token"]}
            response = client.post("/api/v1/student/devices/pairing", json={
                "display_name": "Deniska-S3-SETUP",
                "device_family": "esp32-s3",
            }, headers=headers)
            assert response.status_code == 201, response.text
            session = response.json()
            assert session["device_family"] == "esp32-s3"
            assert session["transport"] == "ble_encrypted_write"

            claimed = client.post("/api/v1/device/claim", json={
                "device_id": session["device_id"],
                "pairing_code": session["pairing_code"],
                "firmware_version": "0.2.1",
            })
            assert claimed.status_code == 200, claimed.text
            token = claimed.json()["device_token"]

            initial_state = client.get("/api/v1/device/owned/session-state", headers={"X-Device-Token": token})
            assert initial_state.status_code == 200
            assert initial_state.json()["session_active"] is False

            blocked = client.post(
                "/api/v1/student/devices/" + session["device_id"] + "/session",
                json={"active": True}, headers=headers,
            )
            assert blocked.status_code == 503

            monkeypatch.setattr(settings, "live_voice_enabled", True)
            monkeypatch.setattr(settings, "live_voice_free_tier_confirmed", True)
            monkeypatch.setattr(settings, "live_voice_student_terms_confirmed", True)
            monkeypatch.setattr(settings, "live_voice_provider", "cloudflare_azure")
            monkeypatch.setattr(settings, "live_voice_model", "@cf/meta/llama-3.3-70b-instruct-fp8-fast")
            monkeypatch.setattr(settings, "live_voice_cloudflare_account_id", "a" * 32)
            monkeypatch.setattr(settings, "live_voice_cloudflare_api_token", SecretStr("test-cf"))
            monkeypatch.setattr(settings, "live_voice_azure_speech_key", SecretStr("test-az"))
            monkeypatch.setattr(settings, "live_voice_azure_speech_region", "eastus")

            started = client.post(
                "/api/v1/student/devices/" + session["device_id"] + "/session",
                json={"active": True}, headers=headers,
            )
            assert started.status_code == 200 and started.json()["session_active"] is True
            active_state = client.get("/api/v1/device/owned/session-state", headers={"X-Device-Token": token})
            assert active_state.status_code == 200 and active_state.json()["session_active"] is True
            stopped = client.post(
                "/api/v1/student/devices/" + session["device_id"] + "/session",
                json={"active": False}, headers=headers,
            )
            assert stopped.status_code == 200 and stopped.json()["session_active"] is False

            heartbeat = client.post("/api/v1/device/owned/heartbeat", headers={
                "X-Device-Token": token,
            }, json={
                "device_id": session["device_id"],
                "firmware_version": "0.2.1",
                "wifi_rssi": -48,
                "microphone_status": "ready",
                "speaker_status": "ready",
                "camera_status": "offline",
                "audio_stream_status": "idle",
            })
            assert heartbeat.status_code == 200, heartbeat.text

            listed = client.get("/api/v1/student/devices")
            assert listed.status_code == 200
            device = listed.json()["devices"][0]
            assert device["device_family"] == "esp32-s3"
            assert device["wifi_rssi"] == -48
            assert device["hardware_status"] == {
                "microphone": "ready", "speaker": "ready",
                "camera": "offline", "camera_enabled": False,
                "camera_server_connected": False, "audio_stream": "idle",
                "session_active": False,
            }
            assert "device_token" not in device
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_paired_esp32_cam_can_send_transient_live_jpeg_and_update_camera_health():
    from backend.app.api.routes import camera

    engine = _client_with_test_db()
    device_id = None
    try:
        with TestClient(app) as client:
            auth = _register(client, "camera-stream-owner@example.com")
            pairing = client.post("/api/v1/student/devices/pairing", json={
                "device_family": "esp32-s3",
            }, headers={"X-CSRF-Token": auth["csrf_token"]}).json()
            device_id = pairing["device_id"]
            claimed = client.post("/api/v1/device/claim", json={
                "device_id": device_id,
                "pairing_code": pairing["pairing_code"],
                "firmware_version": "0.2.1",
            }).json()
            response = client.post(
                "/api/v1/device/camera/live-frame",
                headers={
                    "Content-Type": "image/jpeg",
                    "X-Device-ID": device_id,
                    "X-Device-Token": claimed["device_token"],
                    "X-Camera-ID": "deniska-cam-01",
                },
                content=bytes([0xff, 0xd8, 0xff]) + b"transient-jpeg-frame",
            )
            assert response.status_code == 200, response.text
            assert response.json()["retained"] is False
            assert device_id in camera._live_camera_frames
            listed = client.get("/api/v1/student/devices")
            status = listed.json()["devices"][0]["hardware_status"]
            assert status["camera"] == "streaming"
            assert status["camera_id"] == "deniska-cam-01"
    finally:
        if device_id:
            camera._live_camera_frames.pop(device_id, None)
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_esp32_s3_two_way_command_round_trip_and_owner_can_read_acknowledgement():
    engine = _client_with_test_db()
    try:
        with TestClient(app) as client:
            auth = _register(client, "roundtrip-owner@example.com")
            csrf = {"X-CSRF-Token": auth["csrf_token"]}
            pairing = client.post(
                "/api/v1/student/devices/pairing",
                json={"display_name": "Deniska S3", "device_family": "esp32-s3"},
                headers=csrf,
            )
            assert pairing.status_code == 201, pairing.text
            session = pairing.json()
            claimed = client.post("/api/v1/device/claim", json={
                "device_id": session["device_id"],
                "pairing_code": session["pairing_code"],
                "firmware_version": "0.4.1",
            })
            assert claimed.status_code == 200, claimed.text
            device_headers = {"X-Device-Token": claimed.json()["device_token"]}

            queued = client.post(
                f"/api/v1/student/devices/{session['device_id']}/commands",
                json={"command": "get_status", "payload": {}},
                headers=csrf,
            )
            assert queued.status_code == 201, queued.text
            command_id = queued.json()["command_id"]

            downlink = client.get("/api/v1/device/owned/commands", headers=device_headers)
            assert downlink.status_code == 200, downlink.text
            assert any(item["command_id"] == command_id for item in downlink.json()["commands"])

            ack = client.post(
                f"/api/v1/device/owned/commands/{command_id}/ack",
                headers=device_headers,
                json={"status": "completed", "result": {
                    "firmware_version": "0.4.1", "wifi_rssi": -55,
                }},
            )
            assert ack.status_code == 200, ack.text

            result = client.get(
                f"/api/v1/student/devices/{session['device_id']}/commands/{command_id}"
            )
            assert result.status_code == 200, result.text
            assert result.json()["status"] == "completed"
            assert result.json()["result"] == {
                "firmware_version": "0.4.1", "wifi_rssi": -55,
            }
            hidden = client.get(
                f"/api/v1/student/devices/00000000-0000-4000-8000-000000000001/commands/{command_id}"
            )
            assert hidden.status_code == 404
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_esp32_s3_can_pair_through_unified_device_pair_endpoint():
    engine = _client_with_test_db()
    try:
        with TestClient(app) as client:
            auth = _register(client, "pair-s3-owner@example.com")
            headers = {"X-CSRF-Token": auth["csrf_token"]}
            session = client.post("/api/v1/student/devices/pairing", json={
                "display_name": "Deniska-S3-Pair",
                "device_family": "esp32-s3",
            }, headers=headers).json()
            paired = client.post("/api/v1/device/pair", json={
                "device_id": session["device_id"],
                "pairing_code": session["pairing_code"],
                "software_version": "0.4.2",
            })
            assert paired.status_code == 200, paired.text
            assert paired.json()["status"] == "claimed"
            assert paired.json()["device_token"]
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
