from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base


def _register(client, index):
    response = client.post("/api/v1/student/auth/register", json={
        "email": "mission-" + str(index) + "@example.com",
        "password": "StrongMissionPassword2026!",
        "display_name": "Mission Learner " + str(index),
    })
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def test_missions_are_private_idempotent_and_timezone_preferences_save():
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
    try:
        clients = [TestClient(app), TestClient(app)]
        headers = [_register(clients[0], 0), _register(clients[1], 1)]
        payload = {"mission_type": "daily", "focus_note": "Review one science topic", "available_minutes": 60}
        first = clients[0].post("/api/v1/student/missions", json=payload, headers=headers[0])
        assert first.status_code == 200, first.text
        mission = first.json()["mission"]
        assert mission["total_tasks"] == 4
        assert first.json()["created"] is True

        repeated = clients[0].post("/api/v1/student/missions", json=payload, headers=headers[0])
        assert repeated.status_code == 200
        assert repeated.json()["created"] is False
        assert repeated.json()["mission"]["id"] == mission["id"]

        own = clients[0].get("/api/v1/student/missions")
        other = clients[1].get("/api/v1/student/missions")
        assert len(own.json()["missions"]) == 1
        assert other.json()["missions"] == []

        foreign = clients[1].post(
            "/api/v1/student/missions/" + mission["id"] + "/tasks/start/complete",
            headers=headers[1],
        )
        assert foreign.status_code == 404

        prefs = clients[0].put(
            "/api/v1/student/notifications/preferences",
            json={"enabled": True, "timezone": "Asia/Kathmandu", "morning_time": "06:45", "evening_time": "20:15"},
            headers=headers[0],
        )
        assert prefs.status_code == 200, prefs.text
        assert prefs.json()["enabled"] is True
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
