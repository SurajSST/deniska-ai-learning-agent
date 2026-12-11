from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base


def register(client, email="goal-learner@example.com"):
    response = client.post("/api/v1/student/auth/register", json={
        "email": email,
        "password": "StrongStudyPassword2026!",
        "display_name": "Goal Learner",
        "grade": "Grade 12 Science",
        "target": "MECEE-BL MBBS",
        "subjects": ["Physics", "Chemistry", "Biology"],
        "hours": 4,
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_student_can_create_and_list_private_academic_goals():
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
            created = client.post("/api/v1/student/goals", json={
                "title": "Prepare for MBBS entrance",
                "pathway": "MECEE-BL",
                "target_program": "MBBS",
                "target_exam": "MECEE-BL",
                "target_date": (date.today() + timedelta(days=365)).isoformat(),
                "weekly_study_hours": 28,
                "baseline_note": "Starting with a diagnostic assessment.",
            }, headers=headers)
            assert created.status_code == 201, created.text
            goal = created.json()["goal"]
            assert goal["target_program"] == "MBBS"
            assert goal["plan_status"] == "awaiting_verified_curriculum"

            listed = client.get("/api/v1/student/goals")
            assert listed.status_code == 200
            assert [item["id"] for item in listed.json()["goals"]] == [goal["id"]]
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_student_learning_records_require_owned_goal_and_csrf():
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
            created = client.post("/api/v1/student/goals", json={
                "title": "Prepare for MBBS entrance",
                "pathway": "MECEE-BL",
                "target_program": "MBBS",
                "target_exam": "MECEE-BL",
                "target_date": (date.today() + timedelta(days=365)).isoformat(),
                "weekly_study_hours": 28,
            }, headers=headers)
            goal_id = created.json()["goal"]["id"]

            missing_csrf = client.post(f"/api/v1/student/goals/{goal_id}/records", json={
                "subject": "Biology", "topic": "Cell structure", "activity_type": "study",
                "duration_minutes": 45,
            })
            assert missing_csrf.status_code == 403

            saved = client.post(f"/api/v1/student/goals/{goal_id}/records", json={
                "subject": "Biology", "topic": "Cell structure", "activity_type": "study",
                "duration_minutes": 45, "confidence": 3,
                "reflection": "Need another revision of organelles.",
            }, headers=headers)
            assert saved.status_code == 201, saved.text
            assert saved.json()["record"]["duration_minutes"] == 45

            history = client.get(f"/api/v1/student/goals/{goal_id}/records")
            assert history.status_code == 200
            assert len(history.json()["records"]) == 1
            assert history.json()["records"][0]["topic"] == "Cell structure"

            foreign_goal = client.get("/api/v1/student/goals/not-a-goal/records")
            assert foreign_goal.status_code == 404
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
