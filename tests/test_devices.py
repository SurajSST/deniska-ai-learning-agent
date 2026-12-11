from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from backend.app.core.config import settings
from backend.app.main import app

client = TestClient(app)


def test_device_heartbeat_requires_device_token(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("device-test-secret"))
    monkeypatch.setattr(settings, "data_dir", tmp_path)

    response = client.post(
        "/api/v1/device/heartbeat",
        json={
            "device_id": "deniska-s3",
            "request_id": str(uuid4()),
            "firmware_version": "0.1.0",
            "wifi_rssi": -55,
        },
    )
    assert response.status_code == 401


def test_authenticated_device_heartbeat_is_persisted(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("device-test-secret"))
    monkeypatch.setattr(settings, "data_dir", tmp_path)

    response = client.post(
        "/api/v1/device/heartbeat",
        headers={"X-Device-Token": "device-test-secret"},
        json={
            "device_id": "deniska-s3",
            "request_id": str(uuid4()),
            "firmware_version": "0.1.0",
            "wifi_rssi": -61,
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "accepted"
    assert response.json()["device_id"] == "deniska-s3"

    from backend.app.core.device_store import DeviceStore

    devices = DeviceStore(tmp_path / "devices.sqlite3").list_devices()
    assert len(devices) == 1
    assert devices[0]["device_id"] == "deniska-s3"
    assert devices[0]["firmware_version"] == "0.1.0"
    assert devices[0]["wifi_rssi"] == -61
    assert devices[0]["platform"] == "legacy_device"


def test_device_heartbeat_rejects_out_of_range_signal(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("device-test-secret"))
    response = client.post(
        "/api/v1/device/heartbeat",
        headers={"X-Device-Token": "device-test-secret"},
        json={
            "device_id": "deniska-s3",
            "request_id": str(uuid4()),
            "firmware_version": "0.1.0",
            "wifi_rssi": 20,
        },
    )
    assert response.status_code == 422


def test_device_api_fails_closed_when_token_is_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", None)
    response = client.post(
        "/api/v1/device/heartbeat",
        json={
            "device_id": "deniska-s3",
            "request_id": str(uuid4()),
            "firmware_version": "0.1.0",
            "wifi_rssi": -55,
        },
    )
    assert response.status_code == 503

