from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import Base


def _register(client, index):
    response = client.post("/api/v1/student/auth/register", json={
        "email": "agent-" + str(index) + "@example.com",
        "password": "StrongAgentPassword2026!",
        "display_name": "Agent Learner " + str(index),
    })
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def test_personal_agents_and_optional_history_are_private_per_student():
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
        created = clients[0].post("/api/v1/student/personal-agents", json={
            "name": "Science Mentor",
            "purpose": "Help me understand difficult physics concepts with examples.",
            "tone": "encouraging",
            "memory_scope": "none",
        }, headers=headers[0])
        assert created.status_code == 200, created.text
        agent = created.json()["agent"]
        assert agent["available_tools"] == []

        own = clients[0].get("/api/v1/student/personal-agents")
        other = clients[1].get("/api/v1/student/personal-agents")
        assert len(own.json()["agents"]) == 1
        assert other.json()["agents"] == []

        history = clients[0].get("/api/v1/student/personal-agents/" + agent["id"] + "/history")
        assert history.status_code == 200
        assert history.json() == {"messages": [], "memory_enabled": False}

        foreign = clients[1].get("/api/v1/student/personal-agents/" + agent["id"] + "/history")
        assert foreign.status_code == 404

        deleted = clients[0].delete(
            "/api/v1/student/personal-agents/" + agent["id"],
            headers=headers[0],
        )
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
