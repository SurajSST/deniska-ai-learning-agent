from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base


def test_private_progress_overview_combines_goals_activity_and_mastery_boundaries():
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
            registration = client.post("/api/v1/student/auth/register", json={
                "email": "progress-learner@example.com",
                "password": "StrongProgressPassword2026!",
                "display_name": "Progress Learner",
                "grade": "Grade 12 Science",
                "hours": 4,
            })
            assert registration.status_code == 200, registration.text
            headers = {"X-CSRF-Token": registration.json()["csrf_token"]}

            goal_response = client.post("/api/v1/student/goals", json={
                "title": "Prepare for MBBS entrance",
                "pathway": "MECEE-BL",
                "target_program": "MBBS",
                "target_exam": "MECEE-BL",
                "target_date": (date.today() + timedelta(days=365)).isoformat(),
                "weekly_study_hours": 28,
            }, headers=headers)
            assert goal_response.status_code == 201, goal_response.text
            goal_id = goal_response.json()["goal"]["id"]

            preferences = client.post("/api/v1/student/study-preferences", json={
                "timezone": "Asia/Kathmandu",
            }, headers=headers)
            assert preferences.status_code == 200, preferences.text

            record = client.post(f"/api/v1/student/goals/{goal_id}/records", json={
                "subject": "Biology",
                "topic": "Cell structure",
                "activity_type": "study",
                "duration_minutes": 45,
                "confidence": 3,
            }, headers=headers)
            assert record.status_code == 201, record.text

            response = client.get("/api/v1/student/progress/overview")
            assert response.status_code == 200, response.text
            result = response.json()
            assert result["reporting_timezone"] == "Asia/Kathmandu"
            assert result["study_activity"]["sessions"] == 1
            assert result["study_activity"]["minutes"] == 45
            assert result["study_activity"]["activity_breakdown"] == {"study": 1}
            assert result["goals"][0]["id"] == goal_id
            assert result["goals"][0]["plan_status"] == "awaiting_verified_curriculum"
            assert result["assessments"]["completed"] == 0
            assert result["ranking_enabled"] is False
            assert result["interpretation"]["study_time_is_activity_evidence_not_mastery"] is True
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
