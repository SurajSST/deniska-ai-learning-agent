from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base


def register(client):
    response = client.post("/api/v1/student/auth/register", json={
        "email": "routine-learner@example.com",
        "password": "StrongStudyPassword2026!",
        "display_name": "Routine Learner",
        "grade": "Grade 12 Science",
        "hours": 4,
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_student_controls_and_can_update_routine_preferences():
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
        with TestClient(app) as client:
            auth = register(client)
            headers = {"X-CSRF-Token": auth["csrf_token"]}

            initial = client.get("/api/v1/student/study-preferences")
            assert initial.status_code == 200
            assert initial.json()["preferences"]["configured"] is False

            payload = {
                "timezone": "Asia/Kathmandu",
                "preferred_wake_time": "06:30",
                "preferred_sleep_time": "22:00",
                "fixed_commitments": [{
                    "label": "School",
                    "start_time": "09:00",
                    "end_time": "15:00",
                    "days": [0, 1, 2, 3, 4],
                }],
                "preferred_study_windows": [{
                    "label": "Evening study",
                    "start_time": "17:00",
                    "end_time": "19:00",
                    "days": [0, 1, 2, 3, 4, 5],
                }],
                "preferred_break_minutes": 10,
                "max_study_block_minutes": 45,
                "learner_notes": "Keep Sunday free for family.",
            }
            saved = client.post("/api/v1/student/study-preferences", json=payload, headers=headers)
            assert saved.status_code == 200, saved.text
            preferences = saved.json()["preferences"]
            assert preferences["configured"] is True
            assert preferences["timezone"] == "Asia/Kathmandu"
            assert preferences["fixed_commitments"][0]["label"] == "School"
            assert preferences["max_study_block_minutes"] == 45

            refreshed = client.get("/api/v1/student/study-preferences")
            assert refreshed.json()["preferences"] == preferences
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_routine_preferences_reject_invalid_timezone_and_time_blocks():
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
        with TestClient(app) as client:
            auth = register(client)
            headers = {"X-CSRF-Token": auth["csrf_token"]}
            invalid_timezone = client.post(
                "/api/v1/student/study-preferences",
                json={"timezone": "Mars/Olympus"},
                headers=headers,
            )
            assert invalid_timezone.status_code == 422

            invalid_block = client.post(
                "/api/v1/student/study-preferences",
                json={
                    "timezone": "Asia/Kathmandu",
                    "fixed_commitments": [{
                        "label": "Invalid block",
                        "start_time": "14:00",
                        "end_time": "13:00",
                        "days": [0],
                    }],
                },
                headers=headers,
            )
            assert invalid_block.status_code == 422
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
