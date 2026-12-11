import base64

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base
from backend.app.students.security import hash_password, verify_password


@pytest.fixture
def client():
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
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def register(client):
    response = client.post("/api/v1/student/auth/register", json={
        "email": "learner@example.com",
        "password": "StrongStudyPassword2026!",
        "display_name": "Learner One",
        "grade": "Grade 12 Science",
        "target": "IOE Engineering Entrance",
        "subjects": ["Physics", "Mathematics"],
        "hours": 3,
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_password_hash_is_salted_and_verifiable():
    first = hash_password("StrongStudyPassword2026!")
    second = hash_password("StrongStudyPassword2026!")
    assert first != second
    assert verify_password("StrongStudyPassword2026!", first)
    assert not verify_password("wrong password", first)


def test_registration_creates_account_and_http_only_session(client):
    body = register(client)
    assert body["student"]["email"] == "learner@example.com"
    assert body["student"]["target"] == "IOE Engineering Entrance"
    assert body["usage"]["requests_limit"] == 20
    cookie = client.cookies.get("deniska_student_session")
    assert cookie
    assert "deniska_student_session" in client.cookies


def test_duplicate_email_is_rejected(client):
    register(client)
    response = client.post("/api/v1/student/auth/register", json={
        "email": "LEARNER@example.com",
        "password": "AnotherStrongPassword2026!",
        "display_name": "Second Learner",
    })
    assert response.status_code == 409


def test_login_and_profile_update_require_csrf_for_mutation(client):
    register(client)
    login = client.post("/api/v1/student/auth/login", json={
        "email": "learner@example.com", "password": "StrongStudyPassword2026!"
    })
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    updated = client.patch("/api/v1/student/auth/profile", json={
        "display_name": "Updated Learner", "grade": "Grade 12 Science",
        "target": "MEC Medical Entrance", "subjects": ["Biology", "Chemistry"], "hours": 4,
    }, headers={"X-CSRF-Token": csrf})
    assert updated.status_code == 200
    assert updated.json()["student"]["name"] == "Updated Learner"
    assert updated.json()["student"]["target"] == "MEC Medical Entrance"


def test_agent_catalog_contains_all_twelve_specialists(client):
    response = client.get("/api/v1/agents")
    assert response.status_code == 200
    agents = response.json()["agents"]
    assert len(agents) == 12
    assert all(agent["ai"] in {"model", "vision_model"} for agent in agents)


def test_interest_bridge_is_listed_as_a_learning_specialist(client):
    response = client.get("/api/v1/agents")
    assert response.status_code == 200
    bridge = next(agent for agent in response.json()["agents"] if agent["id"] == "bridge")
    assert bridge["group"] == "learning"
    assert "curriculum" in bridge["description"].lower()


def test_interest_bridge_prompt_respects_unverified_curriculum(client, monkeypatch):
    from backend.app.api.routes import student_agents
    from backend.app.core.config import settings

    class FakeProvider:
        async def generate(self, **kwargs):
            prompt = kwargs["system_prompt"]
            assert "Interest-to-Curriculum Bridge" in prompt
            assert "selected, verified CDC/NEB curriculum" in prompt
            assert "unverified" in prompt
            assert '"interest": "football"' in prompt
            return "Football can introduce projectile motion."

    monkeypatch.setattr(student_agents, "get_provider", lambda *args, **kwargs: FakeProvider())
    monkeypatch.setattr(settings, "student_daily_ai_requests", 20)
    body = register(client)
    response = client.post("/api/v1/agents/run", json={
        "agent_id": "bridge",
        "message": "I enjoy football. Connect it to my Physics learning.",
        "evidence": {"interest": "football", "preferred_style": "real-life examples"},
    }, headers={"X-CSRF-Token": body["csrf_token"]})
    assert response.status_code == 200, response.text
    assert response.json()["agent_id"] == "bridge"
    assert response.json()["ai_connected"] is True

def test_planner_receives_saved_academic_goal_context(client, monkeypatch):
    from datetime import date, timedelta
    from backend.app.api.routes import student_agents
    from backend.app.core.config import settings

    class FakeProvider:
        async def generate(self, **kwargs):
            prompt = kwargs["system_prompt"]
            assert "Saved active academic goals (verified account records)" in prompt
            assert "MECEE-BL" in prompt
            assert "MBBS" in prompt
            assert '"weekly_study_hours": 28' in prompt
            assert "Recent learning records (saved student evidence" in prompt
            assert "Learner-confirmed routine preferences (null means ask" in prompt
            assert "Asia/Kathmandu" in prompt
            assert "Evening study" in prompt
            assert '"duration_minutes": 45' in prompt
            assert "Cell structure" in prompt
            return "I will adapt the next milestones using verified syllabus sources and the learner's study evidence."

    monkeypatch.setattr(student_agents, "get_provider", lambda *args, **kwargs: FakeProvider())
    monkeypatch.setattr(settings, "student_daily_ai_requests", 20)
    body = register(client)
    headers = {"X-CSRF-Token": body["csrf_token"]}
    goal = client.post("/api/v1/student/goals", json={
        "title": "Prepare for MBBS entrance", "pathway": "MECEE-BL",
        "target_program": "MBBS", "target_exam": "MECEE-BL",
        "target_date": (date.today() + timedelta(days=365)).isoformat(),
        "weekly_study_hours": 28,
    }, headers=headers)
    assert goal.status_code == 201, goal.text
    goal_id = goal.json()["goal"]["id"]
    record = client.post(f"/api/v1/student/goals/{goal_id}/records", json={
        "subject": "Biology", "topic": "Cell structure", "activity_type": "study",
        "duration_minutes": 45, "confidence": 2,
        "reflection": "I need another explanation of organelles.",
    }, headers=headers)
    assert record.status_code == 201, record.text
    preferences = client.post("/api/v1/student/study-preferences", json={
        "timezone": "Asia/Kathmandu", "preferred_wake_time": "06:30",
        "preferred_sleep_time": "22:00",
        "preferred_study_windows": [{"label": "Evening study", "start_time": "17:00", "end_time": "19:00", "days": [0, 1, 2, 3, 4]}],
    }, headers=headers)
    assert preferences.status_code == 200, preferences.text
    response = client.post("/api/v1/agents/run", json={
        "agent_id": "planner", "message": "Help me plan my MBBS preparation.",
    }, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["agent_id"] == "planner"

def test_agent_execution_requires_authenticated_student(client):
    response = client.post("/api/v1/agents/run", json={
        "agent_id": "tutor", "message": "Explain Newton's second law"
    })
    assert response.status_code == 401


def test_agent_execution_requires_csrf_token(client):
    register(client)
    response = client.post("/api/v1/agents/run", json={
        "agent_id": "tutor", "message": "Explain Newton's second law"
    })
    assert response.status_code == 403


def test_vision_agent_requires_an_image(client):
    body = register(client)
    response = client.post("/api/v1/agents/run", json={
        "agent_id": "vision", "message": "Explain this diagram"
    }, headers={"X-CSRF-Token": body["csrf_token"]})
    assert response.status_code == 422


def test_agent_uses_ai_provider_and_student_quota(client, monkeypatch):
    from backend.app.api.routes import student_agents
    from backend.app.core.config import settings

    class FakeProvider:
        async def generate(self, **kwargs):
            assert "Verified student account profile" in kwargs["system_prompt"]
            return "AI-generated explanation."

    monkeypatch.setattr(student_agents, "get_provider", lambda *args, **kwargs: FakeProvider())
    monkeypatch.setattr(settings, "student_daily_ai_requests", 2)
    monkeypatch.setattr(settings, "student_daily_token_budget", 20000)
    body = register(client)
    headers = {"X-CSRF-Token": body["csrf_token"]}
    payload = {"agent_id": "tutor", "message": "Explain Newton's second law with an example."}
    first = client.post("/api/v1/agents/run", json=payload, headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["execution"] == "ai_provider"
    assert first.json()["ai_connected"] is True
    assert first.json()["usage"]["requests_remaining"] == 1
    second = client.post("/api/v1/agents/run", json=payload, headers=headers)
    assert second.status_code == 200
    third = client.post("/api/v1/agents/run", json=payload, headers=headers)
    assert third.status_code == 429


def test_vision_passes_base64_image_to_vision_provider(client, monkeypatch):
    from backend.app.api.routes import student_agents
    from backend.app.core.config import settings

    class FakeProvider:
        async def generate(self, **kwargs):
            assert kwargs["image_data"] == base64.b64encode(b"image").decode()
            assert kwargs["image_mime_type"] == "image/png"
            return "The supplied image is ready for explanation."

    monkeypatch.setattr(student_agents, "get_provider", lambda *args, **kwargs: FakeProvider())
    monkeypatch.setattr(settings, "student_daily_ai_requests", 20)
    body = register(client)
    response = client.post("/api/v1/agents/run", json={
        "agent_id": "vision", "message": "Explain this picture",
        "image_data": base64.b64encode(b"image").decode(), "image_mime_type": "image/png",
    }, headers={"X-CSRF-Token": body["csrf_token"]})
    assert response.status_code == 200, response.text
    assert response.json()["ai_connected"] is True


def test_logout_revokes_session(client):
    body = register(client)
    response = client.post("/api/v1/student/auth/logout", headers={"X-CSRF-Token": body["csrf_token"]})
    assert response.status_code == 200
    me = client.get("/api/v1/student/auth/me")
    assert me.status_code == 401


def test_tutor_receives_explicitly_selected_verified_lesson_context(client, monkeypatch):
    from backend.app.api.routes import student_agents
    from backend.app.core.config import settings
    from backend.app.students.models import CurriculumNode, CurriculumPassage, CurriculumSource

    class FakeProvider:
        async def generate(self, **kwargs):
            prompt = kwargs["system_prompt"]
            assert "Explicitly selected verified lesson" in prompt
            assert "Cell structure" in prompt
            assert '"page_start": 16' in prompt
            assert "Grade 11 Biology curriculum" in prompt
            return "The cell is the basic unit of life."

    monkeypatch.setattr(student_agents, "get_provider", lambda *args, **kwargs: FakeProvider())
    monkeypatch.setattr(settings, "student_daily_ai_requests", 20)
    body = register(client)
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        source = CurriculumSource(
            source_key="cdc-tutor-selected-lesson",
            issuer="Curriculum Development Centre, Nepal",
            title="Grade 11 Biology curriculum",
            source_url="https://example.org/biology.pdf",
            framework="CDC_GRADE_11_12",
            version_label="test-2082",
            ingestion_status="complete",
            verification_status="verified",
        )
        db.add(source)
        db.flush()
        node = CurriculumNode(
            source_id=source.id, node_code="BIO-CELL", node_type="topic",
            title="Cell structure", grade_level=11, subject_code="BIO",
            learning_outcome="Explain cell structure.",
            verification_status="verified",
        )
        db.add(node)
        db.flush()
        db.add(CurriculumPassage(
            source_id=source.id, node_id=node.id, page_start=16, page_end=16,
            section_label="Cell theory", language="en",
            content_text="The cell is the basic unit of life.",
            content_sha256="tutor-cell-page-16", verification_status="verified",
        ))
        db.commit()
        node_id = node.id
    finally:
        db_generator.close()

    response = client.post("/api/v1/agents/run", json={
        "agent_id": "tutor", "message": "Explain this lesson in simple Nepali.",
        "curriculum_node_id": node_id,
    }, headers={"X-CSRF-Token": body["csrf_token"]})
    assert response.status_code == 200, response.text
    assert response.json()["ai_connected"] is True


def test_tutor_rejects_selected_unpublished_lesson(client, monkeypatch):
    from backend.app.api.routes import student_agents
    from backend.app.core.config import settings
    from backend.app.students.models import CurriculumNode, CurriculumSource

    class FakeProvider:
        async def generate(self, **kwargs):
            raise AssertionError("The AI provider must not run for an unpublished lesson.")

    monkeypatch.setattr(student_agents, "get_provider", lambda *args, **kwargs: FakeProvider())
    monkeypatch.setattr(settings, "student_daily_ai_requests", 20)
    body = register(client)
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        source = CurriculumSource(
            source_key="cdc-tutor-unpublished",
            issuer="Curriculum Development Centre, Nepal",
            title="Unpublished Biology curriculum",
            source_url="https://example.org/unpublished.pdf",
            framework="CDC_GRADE_11_12",
            version_label="draft",
            ingestion_status="identified",
            verification_status="unverified",
        )
        db.add(source)
        db.flush()
        node = CurriculumNode(
            source_id=source.id, node_code="BIO-DRAFT", node_type="topic",
            title="Draft topic", grade_level=11, subject_code="BIO",
            verification_status="verified",
        )
        db.add(node)
        db.commit()
        node_id = node.id
    finally:
        db_generator.close()

    response = client.post("/api/v1/agents/run", json={
        "agent_id": "tutor", "message": "Teach this selected topic.",
        "curriculum_node_id": node_id,
    }, headers={"X-CSRF-Token": body["csrf_token"]})
    assert response.status_code == 404


def test_profile_update_rejects_blank_name_and_sanitizes_subjects(client):
    body = register(client)
    headers = {"X-CSRF-Token": body["csrf_token"]}
    bad = client.patch("/api/v1/student/auth/profile", json={
        "display_name": "   ", "grade": "Grade 12 Science",
        "target": "", "subjects": ["Physics"], "hours": 2,
    }, headers=headers)
    assert bad.status_code == 422

    clean = client.patch("/api/v1/student/auth/profile", json={
        "display_name": "  Asha   Sharma  ", "grade": "Grade 12 Science",
        "target": "IOE", "subjects": ["  Physics  ", "", "Physics", "Chemistry"], "hours": 3,
    }, headers=headers)
    assert clean.status_code == 200
    assert clean.json()["student"]["name"] == "Asha Sharma"
    assert clean.json()["student"]["subjects"] == ["Physics", "Chemistry"]
