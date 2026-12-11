from starlette.requests import Request
from fastapi.testclient import TestClient

from backend.app.core.client_ip import client_ip_for_rate_limit
from backend.app.main import app

client = TestClient(app)


def test_rate_limit_identity_ignores_untrusted_forwarded_headers():
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [(b"x-real-ip", b"198.51.100.77"), (b"x-forwarded-for", b"198.51.100.88")],
        "client": ("10.0.0.12", 12345),
        "server": ("example.test", 443),
    }
    request = Request(scope)
    assert client_ip_for_rate_limit(request) == "10.0.0.12"


def test_security_headers_are_present():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-permitted-cross-domain-policies"] == "none"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"


def test_student_auth_responses_are_not_cached():
    response = client.get("/api/v1/student/auth/me")
    assert response.status_code in {401, 503}
    assert response.headers["cache-control"] == "no-store"


def test_device_header_is_allowed_by_cors_preflight():
    response = client.options(
        "/api/v1/device/heartbeat",
        headers={
            "Origin": "http://localhost:5500",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-device-token,content-type",
        },
    )
    assert response.status_code == 200
    assert "x-device-token" in response.headers["access-control-allow-headers"].lower()


def test_student_cookie_is_secure_for_prod_alias(monkeypatch):
    from fastapi import Response
    from backend.app.core.config import settings
    from backend.app.students.security import set_student_cookie

    monkeypatch.setattr(settings, "app_env", "prod")
    response = Response()
    set_student_cookie(response, "test-session")
    assert "secure" in response.headers["set-cookie"].lower()
