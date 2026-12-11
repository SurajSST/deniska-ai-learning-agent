from fastapi.testclient import TestClient
from pydantic import SecretStr

from backend.app.api.routes import camera
from backend.app.core.config import settings
from backend.app.main import app

client = TestClient(app)


def test_camera_live_frame_is_accepted_as_transient_data(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    camera._live_camera_frames.clear()
    response = client.post(
        "/api/v1/device/camera/frame",
        headers={"X-Device-Token": "camera-secret"},
        data={"device_id": "deniska-cam-01"},
        files={"file": ("frame.jpg", b"\xff\xd8\xffjpeg-frame", "image/jpeg")},
    )
    assert response.status_code == 200
    assert response.json()["retained"] is False
    assert camera._live_camera_frames["deniska-cam-01"][1] == b"\xff\xd8\xffjpeg-frame"


def test_camera_live_frame_requires_authentication(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    response = client.post(
        "/api/v1/device/camera/frame",
        data={"device_id": "deniska-cam-01"},
        files={"file": ("frame.jpg", b"\xff\xd8\xffjpeg-frame", "image/jpeg")},
    )
    assert response.status_code == 401


def test_camera_live_frame_rejects_non_jpeg(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    response = client.post(
        "/api/v1/device/camera/frame",
        headers={"X-Device-Token": "camera-secret"},
        data={"device_id": "deniska-cam-01"},
        files={"file": ("frame.png", b"not-jpeg", "image/png")},
    )
    assert response.status_code == 415
