from fastapi.testclient import TestClient
from pydantic import SecretStr

from backend.app.core.config import settings
from backend.app.main import app

client = TestClient(app)


class FakeVisionProvider:
    async def generate(self, **kwargs):
        assert kwargs["image_data"]
        assert kwargs["image_mime_type"] == "image/jpeg"
        assert "विज्ञान" in kwargs["system_prompt"]
        return "तस्बिरमा विज्ञानसम्बन्धी चित्र देखिन्छ।"


def _jpeg_upload():
    return {"file": ("sample.jpg", b"\xff\xd8\xffvalid-test-image-bytes", "image/jpeg")}


def test_camera_analysis_requires_device_token(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    response = client.post(
        "/api/v1/device/camera/analyze",
        headers={"X-Device-Token": "wrong"},
        files=_jpeg_upload(),
    )
    assert response.status_code == 401


def test_camera_analysis_validates_real_image_signature(monkeypatch):
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    response = client.post(
        "/api/v1/device/camera/analyze",
        headers={"X-Device-Token": "camera-secret"},
        files={"file": ("fake.jpg", b"not-a-jpeg", "image/jpeg")},
    )
    assert response.status_code == 415


def test_camera_analysis_rejects_oversized_image(monkeypatch):
    from backend.app.api.routes.camera import MAX_IMAGE_BYTES
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    response = client.post(
        "/api/v1/device/camera/analyze",
        headers={"X-Device-Token": "camera-secret"},
        files={"file": ("large.jpg", b"\xff\xd8\xff" + b"x" * MAX_IMAGE_BYTES, "image/jpeg")},
    )
    assert response.status_code == 413


def test_camera_analysis_uses_vision_provider_without_retaining_image(monkeypatch):
    from backend.app.api.routes import camera
    from backend.app.core.admin_store import AdminStore

    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    monkeypatch.setattr(AdminStore, "read_settings", lambda self, defaults: {
        "provider": "openai", "model": "vision-test-model", "base_url": ""
    })
    monkeypatch.setattr(camera, "get_provider", lambda *args, **kwargs: FakeVisionProvider())

    response = client.post(
        "/api/v1/device/camera/analyze",
        headers={"X-Device-Token": "camera-secret"},
        data={"question": "यो चित्रमा के छ?", "language": "ne"},
        files=_jpeg_upload(),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["analysis"] == "तस्बिरमा विज्ञानसम्बन्धी चित्र देखिन्छ।"
    assert payload["image_retained"] is False
    assert payload["curriculum_verified"] is False


def test_camera_analysis_falls_back_to_environment_on_read_only_filesystem(monkeypatch):
    from backend.app.api.routes import camera
    from backend.app.core.admin_store import AdminStore

    captured = {}
    monkeypatch.setattr(settings, "device_api_token", SecretStr("camera-secret"))
    monkeypatch.setattr(settings, "ai_provider", "openai")
    monkeypatch.setattr(settings, "ai_model", "vision-env-model")
    monkeypatch.setattr(settings, "ai_base_url", "")
    def unavailable_sqlite(self, defaults):
        raise OSError("read-only deployment filesystem")
    monkeypatch.setattr(AdminStore, "read_settings", unavailable_sqlite)

    def fake_get_provider(name, *, model, base_url):
        captured.update(provider=name, model=model, base_url=base_url)
        return FakeVisionProvider()
    monkeypatch.setattr(camera, "get_provider", fake_get_provider)

    response = client.post(
        "/api/v1/device/camera/analyze",
        headers={"X-Device-Token": "camera-secret"},
        data={"question": "यो चित्रमा के छ?", "language": "ne"},
        files=_jpeg_upload(),
    )
    assert response.status_code == 200
    assert captured == {"provider": "openai", "model": "vision-env-model", "base_url": ""}
