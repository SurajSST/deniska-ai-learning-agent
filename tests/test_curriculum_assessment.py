from datetime import datetime, timedelta, timezone

import pytest
import uuid
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.curriculum.assessment import (
    calculate_topic_mastery, create_question, refresh_topic_mastery, start_attempt, submit_attempt,
)
from backend.app.students.models import (
    Base, CurriculumNode, CurriculumPassage, CurriculumQuestion, CurriculumSource,
    StudentAccount, StudentAssessmentAttempt, StudentGoal, StudentTopicMastery,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def make_published_topic(db):
    source = CurriculumSource(
        source_key=f"quiz-source-{uuid.uuid4()}", issuer="CDC", title="Biology curriculum",
        source_url="https://example.org/biology.pdf", framework="CDC_GRADE_11_12",
        version_label="v1", ingestion_status="complete", verification_status="verified",
    )
    db.add(source)
    db.flush()
    node = CurriculumNode(
        source_id=source.id, node_code="BIO-CELL", node_type="topic",
        title="Cell structure", grade_level=11, subject_code="BIO",
        section_key="biology", page_start=1, page_end=1,
        verification_status="verified",
    )
    db.add(node)
    db.flush()
    passage = CurriculumPassage(
        source_id=source.id, node_id=node.id, page_start=1, page_end=1,
        section_label="Cell structure", language="en",
        content_text="The cell is the basic unit of life.",
        content_sha256="quiz-passage-hash", verification_status="verified",
    )
    db.add(passage)
    db.flush()
    return source, node, passage


def test_question_creation_defaults_to_unreviewed_and_checks_source_mapping(db):
    source, node, passage = make_published_topic(db)
    question = create_question(
        db, source_id=source.id, node_id=node.id, passage_id=passage.id,
        question_type="mcq_single", prompt="What is the basic unit of life?",
        options=["Cell", "Tissue", "Organ"], correct_option="Cell",
        explanation="The cell is the basic unit of life.",
    )
    assert question.verification_status == "unreviewed"
    other_source, _, other_passage = make_published_topic(db)
    with pytest.raises(ValueError, match="same source"):
        create_question(
            db, source_id=source.id, node_id=node.id, passage_id=other_passage.id,
            question_type="mcq_single", prompt="Invalid",
            options=["A", "B"], correct_option="A",
        )


def test_student_attempt_scores_server_side_and_creates_mastery_evidence(db):
    source, node, passage = make_published_topic(db)
    student = StudentAccount(
        email="quiz@example.com", password_hash="hash", display_name="Quiz Learner",
        grade="Grade 11", target="", subjects_json="[]", daily_hours=2,
    )
    db.add(student)
    db.flush()
    question_ids = []
    for index in range(5):
        question = create_question(
            db, source_id=source.id, node_id=node.id, passage_id=passage.id,
            question_type="mcq_single", prompt=f"Question {index + 1}",
            options=["A", "B", "C"], correct_option="A",
        )
        question.verification_status = "verified"
        question_ids.append(question.id)
    db.flush()

    attempt, questions = start_attempt(
        db, student=student, node_id=node.id, assessment_type="baseline", question_count=5,
    )
    assert len(questions) == 5
    answers = {question["id"]: "A" for question in questions}
    submitted, mastery = submit_attempt(
        db, student=student, attempt_id=attempt.id, answers=answers,
    )
    assert submitted.status == "completed"
    assert submitted.correct_count == 5
    assert submitted.score_percent == 100
    assert mastery.evidence_count == 1
    assert mastery.status == "insufficient_evidence"
    assert db.scalars(select(StudentAssessmentAttempt).where(StudentAssessmentAttempt.user_id == student.id)).first() is not None


def test_attempt_cannot_be_submitted_twice_or_by_another_student(db):
    source, node, passage = make_published_topic(db)
    student = StudentAccount(email="one@example.com", password_hash="x", display_name="One", grade="11", target="", subjects_json="[]", daily_hours=2)
    other = StudentAccount(email="two@example.com", password_hash="x", display_name="Two", grade="11", target="", subjects_json="[]", daily_hours=2)
    db.add_all([student, other])
    db.flush()
    for index in range(5):
        question = create_question(
            db, source_id=source.id, node_id=node.id, passage_id=passage.id,
            question_type="true_false", prompt=f"Statement {index}",
            options=["True", "False"], correct_option="True",
        )
        question.verification_status = "verified"
    db.flush()
    attempt, questions = start_attempt(db, student=student, node_id=node.id, assessment_type="practice", question_count=5)
    answers = {item["id"]: "True" for item in questions}
    with pytest.raises(ValueError, match="not found"):
        submit_attempt(db, student=other, attempt_id=attempt.id, answers=answers)
    submit_attempt(db, student=student, attempt_id=attempt.id, answers=answers)
    with pytest.raises(ValueError, match="already been submitted"):
        submit_attempt(db, student=student, attempt_id=attempt.id, answers=answers)


def test_mastery_requires_three_assessments_and_a_delayed_recall_pass():
    now = datetime(2026, 11, 20, tzinfo=timezone.utc)
    attempts = [
        StudentAssessmentAttempt(status="completed", score_percent=95, assessment_type="practice", completed_at=now - timedelta(days=1)),
        StudentAssessmentAttempt(status="completed", score_percent=90, assessment_type="practice", completed_at=now - timedelta(days=2)),
    ]
    result = calculate_topic_mastery(attempts, now=now)
    assert result["status"] == "insufficient_evidence"

    attempts.append(StudentAssessmentAttempt(status="completed", score_percent=88, assessment_type="delayed_recall", completed_at=now - timedelta(days=8)))
    result = calculate_topic_mastery(attempts, now=now)
    assert result["status"] == "mastered"
    assert result["evidence_count"] == 3
    assert result["delayed_recall_count"] == 1


def test_low_scores_trigger_review_and_mastery_ignores_incomplete_attempts():
    now = datetime(2026, 11, 20, tzinfo=timezone.utc)
    attempts = [
        StudentAssessmentAttempt(status="completed", score_percent=40, assessment_type="practice", completed_at=now),
        StudentAssessmentAttempt(status="completed", score_percent=45, assessment_type="practice", completed_at=now),
        StudentAssessmentAttempt(status="completed", score_percent=50, assessment_type="delayed_recall", completed_at=now),
        StudentAssessmentAttempt(status="open", score_percent=None, assessment_type="practice", completed_at=None),
    ]
    result = calculate_topic_mastery(attempts, now=now)
    assert result["status"] == "needs_review"
    assert result["evidence_count"] == 3
    assert result["delayed_recall_count"] == 1
