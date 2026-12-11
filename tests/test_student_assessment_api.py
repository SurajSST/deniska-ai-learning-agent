import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.students.database import get_db
from backend.app.students.models import (
    Base, CurriculumNode, CurriculumPassage, CurriculumQuestion,
    CurriculumSource, StudentAccount,
)


def test_student_can_take_and_submit_a_verified_topic_assessment():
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
                "email": "assessment-learner@example.com",
                "password": "StrongAssessmentPassword2026!",
                "display_name": "Assessment Learner",
                "grade": "Grade 11 Science",
                "hours": 3,
            })
            assert registration.status_code == 200, registration.text
            headers = {"X-CSRF-Token": registration.json()["csrf_token"]}

            with factory() as db:
                student = db.scalar(select(StudentAccount).where(StudentAccount.email == "assessment-learner@example.com"))
                source = CurriculumSource(
                    source_key="api-assessment-source",
                    issuer="CDC",
                    title="Verified Biology",
                    source_url="https://example.org/biology.pdf",
                    framework="CDC_GRADE_11_12",
                    version_label="v1",
                    ingestion_status="complete",
                    verification_status="verified",
                )
                db.add(source)
                db.flush()
                node = CurriculumNode(
                    source_id=source.id, node_code="BIO-CELL", node_type="topic",
                    title="Cell structure", grade_level=11, subject_code="BIO",
                    verification_status="verified",
                )
                db.add(node)
                db.flush()
                passage = CurriculumPassage(
                    source_id=source.id, node_id=node.id, page_start=10, page_end=10,
                    section_label="Cell structure", language="en",
                    content_text="The cell is the basic unit of life.",
                    content_sha256="assessment-api-page-10",
                    verification_status="verified",
                )
                db.add(passage)
                db.flush()
                for index in range(5):
                    db.add(CurriculumQuestion(
                        source_id=source.id,
                        node_id=node.id,
                        passage_id=passage.id,
                        question_type="mcq_single",
                        prompt=f"Question {index + 1}: choose the correct answer.",
                        options_json=json.dumps(["A", "B"]),
                        correct_option="A",
                        explanation="A is correct.",
                        difficulty="easy",
                        verification_status="verified",
                    ))
                db.commit()
                node_id = node.id

            started = client.post("/api/v1/student/diagnostics/attempts", json={
                "node_id": node_id,
                "assessment_type": "baseline",
                "question_count": 5,
            }, headers=headers)
            assert started.status_code == 201, started.text
            attempt = started.json()
            assert attempt["topic"] == "Cell structure"
            assert len(attempt["questions"]) == 5
            assert all("correct_option" not in question for question in attempt["questions"])

            answers = {question["id"]: "A" for question in attempt["questions"]}
            submitted = client.post(
                f"/api/v1/student/diagnostics/attempts/{attempt['attempt_id']}/submit",
                json={"answers": answers},
                headers=headers,
            )
            assert submitted.status_code == 200, submitted.text
            result = submitted.json()
            assert result["score_percent"] == 100
            assert result["correct_count"] == 5
            assert result["topic_mastery"]["status"] == "insufficient_evidence"
            assert result["note"].find("chat volume") >= 0

            repeated = client.post(
                f"/api/v1/student/diagnostics/attempts/{attempt['attempt_id']}/submit",
                json={"answers": answers},
                headers=headers,
            )
            assert repeated.status_code == 409

            mastery = client.get("/api/v1/student/diagnostics/mastery")
            assert mastery.status_code == 200
            assert mastery.json()["ranking_enabled"] is False
            assert mastery.json()["mastery"][0]["topic"] == "Cell structure"
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
