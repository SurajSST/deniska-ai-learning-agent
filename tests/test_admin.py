from fastapi.testclient import TestClient
from pydantic import SecretStr
from backend.app.admin.auth import login_rate_limiter
from backend.app.core.admin_store import AdminStore, get_admin_store
from backend.app.core.config import settings
from backend.app.main import app
def setup_client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "admin_username", "deniska-owner")
    monkeypatch.setattr(settings, "admin_password", SecretStr("a-strong-test-password-2026"))
    monkeypatch.setattr(settings, "app_env", "test")
    app.dependency_overrides[get_admin_store] = lambda: AdminStore(tmp_path / "admin.sqlite3")
    login_rate_limiter.clear()
    return TestClient(app)
def test_admin_and_chat_require_authentication(tmp_path, monkeypatch):
    client = setup_client(tmp_path, monkeypatch)
    assert client.get("/admin").status_code == 200
    assert client.get("/admin-assets/admin.js").status_code == 200
    assert client.get("/admin-assets/admin.css").status_code == 200
    assert client.get("/api/v1/admin/settings").status_code == 401
    assert client.post("/api/v1/agent/chat", json={"message": "Explain DNA"}).status_code == 401
    app.dependency_overrides.clear()
def test_login_csrf_settings_persistence_and_logout(tmp_path, monkeypatch):
    client = setup_client(tmp_path, monkeypatch)
    assert "default-src 'self'" in client.get("/admin").headers["content-security-policy"]
    res = client.post("/api/v1/admin/auth/login", json={"username": "deniska-owner", "password": "a-strong-test-password-2026"})
    assert res.status_code == 200 and "httponly" in res.headers["set-cookie"].lower()
    loaded = client.get("/api/v1/admin/settings")
    assert loaded.status_code == 200
    csrf = loaded.json()["csrf_token"]
    values = {"provider": "openai", "model": "example-model", "system_prompt": "Teach with guided steps.", "language": "mixed", "voice": "", "context_limit": 6000}
    assert client.put("/api/v1/admin/settings", json=values).status_code == 403
    saved = client.put("/api/v1/admin/settings", json=values, headers={"X-CSRF-Token": csrf})
    assert saved.status_code == 200 and saved.json()["model"] == "example-model"
    assert client.get("/api/v1/admin/settings").json()["settings"]["context_limit"] == 6000
    events = client.get("/api/v1/admin/audit").json()["events"]
    assert any(event["action"] == "settings.updated" for event in events)
    assert client.post("/api/v1/admin/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get("/api/v1/admin/settings").status_code == 401
    app.dependency_overrides.clear()
def test_login_disabled_without_environment_credentials(monkeypatch):
    monkeypatch.setattr(settings, "admin_username", None)
    monkeypatch.setattr(settings, "admin_password", None)
    login_rate_limiter.clear()
    client = TestClient(app)
    res = client.post("/api/v1/admin/auth/login", json={"username": "owner", "password": "long-enough-password"})
    assert res.status_code == 503

def test_login_rate_limit_blocks_sixth_attempt(tmp_path, monkeypatch):
    client = setup_client(tmp_path, monkeypatch)
    for _ in range(5):
        response = client.post("/api/v1/admin/auth/login", json={"username": "deniska-owner", "password": "incorrect"})
        assert response.status_code == 401
    assert client.post("/api/v1/admin/auth/login", json={"username": "deniska-owner", "password": "incorrect"}).status_code == 429
    app.dependency_overrides.clear()