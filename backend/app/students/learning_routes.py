from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Literal
import json
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.students.database import get_db
from backend.app.students.models import (
    CurriculumNode, CurriculumQuestion, StudentAccount, StudentAssessmentAnswer,
    StudentAssessmentAttempt, StudentGoal, StudentLearningRecord,
    StudentStudyPreferences, StudentTopicMastery,
)
from backend.app.students.security import require_student_csrf, get_current_student

router = APIRouter(prefix="/student", tags=["student-learning"])


class GoalCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    pathway: str = Field(min_length=2, max_length=80)
    target_program: str = Field(default="", max_length=120)
    target_exam: str = Field(default="", max_length=120)
    target_date: date
    weekly_study_hours: int = Field(ge=1, le=80)
    baseline_note: str = Field(default="", max_length=1000)


class LearningRecordCreate(BaseModel):
    subject: str = Field(min_length=2, max_length=80)
    topic: str = Field(min_length=1, max_length=180)
    activity_type: str = Field(pattern="^(study|practice|revision|quiz|mock_exam|reading)$")
    duration_minutes: int = Field(ge=1, le=720)
    score_percent: int | None = Field(default=None, ge=0, le=100)
    confidence: int | None = Field(default=None, ge=1, le=5)
    reflection: str = Field(default="", max_length=500)


def _goal_payload(goal: StudentGoal) -> dict:
    return {
        "id": goal.id,
        "title": goal.title,
        "pathway": goal.pathway,
        "target_program": goal.target_program,
        "target_exam": goal.target_exam,
        "target_date": goal.target_date.isoformat(),
        "weekly_study_hours": goal.weekly_study_hours,
        "baseline_note": goal.baseline_note,
        "status": goal.status,
        "created_at": goal.created_at.isoformat() if goal.created_at else None,
        "plan_status": "awaiting_verified_curriculum",
    }


def _record_payload(record: StudentLearningRecord) -> dict:
    return {
        "id": record.id,
        "goal_id": record.goal_id,
        "subject": record.subject,
        "topic": record.topic,
        "activity_type": record.activity_type,
        "duration_minutes": record.duration_minutes,
        "score_percent": record.score_percent,
        "confidence": record.confidence,
        "reflection": record.reflection,
        "recorded_at": record.recorded_at.isoformat() if record.recorded_at else None,
    }


@router.post("/goals", status_code=201)
def create_goal(
    payload: GoalCreate,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    if payload.target_date <= date.today():
        raise HTTPException(422, "The target date must be in the future.")
    goal = StudentGoal(user_id=student.id, **payload.model_dump())
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return {"goal": _goal_payload(goal)}


@router.get("/goals")
def list_goals(
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    goals = db.scalars(
        select(StudentGoal).where(StudentGoal.user_id == student.id).order_by(StudentGoal.created_at.desc())
    ).all()
    return {"goals": [_goal_payload(goal) for goal in goals]}


@router.post("/goals/{goal_id}/records", status_code=201)
def add_learning_record(
    goal_id: str,
    payload: LearningRecordCreate,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    goal = db.scalar(select(StudentGoal).where(StudentGoal.id == goal_id, StudentGoal.user_id == student.id))
    if goal is None:
        raise HTTPException(404, "Learning goal not found.")
    record = StudentLearningRecord(user_id=student.id, goal_id=goal.id, **payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"record": _record_payload(record)}


@router.get("/goals/{goal_id}/records")
def list_learning_records(
    goal_id: str,
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    goal = db.scalar(select(StudentGoal).where(StudentGoal.id == goal_id, StudentGoal.user_id == student.id))
    if goal is None:
        raise HTTPException(404, "Learning goal not found.")
    records = db.scalars(
        select(StudentLearningRecord)
        .where(StudentLearningRecord.goal_id == goal.id, StudentLearningRecord.user_id == student.id)
        .order_by(StudentLearningRecord.recorded_at.desc())
        .limit(200)
    ).all()
    return {"records": [_record_payload(record) for record in records]}



class RoutineBlock(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    days: list[int] = Field(default_factory=lambda: list(range(7)), min_length=1, max_length=7)

    @field_validator("days")
    @classmethod
    def valid_days(cls, value: list[int]) -> list[int]:
        if any(day < 0 or day > 6 for day in value) or len(set(value)) != len(value):
            raise ValueError("Days must be unique values from 0 (Monday) to 6 (Sunday).")
        return value

    @field_validator("end_time")
    @classmethod
    def end_after_start(cls, value: str, info):
        start = info.data.get("start_time")
        if start and datetime.strptime(value, "%H:%M").time() <= datetime.strptime(start, "%H:%M").time():
            raise ValueError("A routine block must end after it starts on the same day.")
        return value


class StudyPreferencesCreate(BaseModel):
    timezone: str = Field(default="", max_length=80)
    preferred_wake_time: str = Field(default="", pattern=r"^$|^([01]\d|2[0-3]):[0-5]\d$")
    preferred_sleep_time: str = Field(default="", pattern=r"^$|^([01]\d|2[0-3]):[0-5]\d$")
    fixed_commitments: list[RoutineBlock] = Field(default_factory=list, max_length=20)
    preferred_study_windows: list[RoutineBlock] = Field(default_factory=list, max_length=20)
    preferred_break_minutes: int = Field(default=10, ge=5, le=60)
    max_study_block_minutes: int = Field(default=50, ge=20, le=120)
    learner_notes: str = Field(default="", max_length=500)

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        value = value.strip()
        if value:
            try:
                ZoneInfo(value)
            except ZoneInfoNotFoundError as exc:
                raise ValueError("Choose a valid IANA timezone, such as Asia/Kathmandu.") from exc
        return value


def _preferences_payload(preferences: StudentStudyPreferences | None) -> dict:
    if preferences is None:
        return {
            "configured": False,
            "timezone": "",
            "preferred_wake_time": "",
            "preferred_sleep_time": "",
            "fixed_commitments": [],
            "preferred_study_windows": [],
            "preferred_break_minutes": 10,
            "max_study_block_minutes": 50,
            "learner_notes": "",
            "note": "Routine constraints have not been provided by the learner.",
        }
    return {
        "configured": bool(preferences.timezone or preferences.preferred_wake_time or preferences.preferred_sleep_time or preferences.fixed_commitments_json != "[]" or preferences.preferred_study_windows_json != "[]"),
        "timezone": preferences.timezone,
        "preferred_wake_time": preferences.preferred_wake_time,
        "preferred_sleep_time": preferences.preferred_sleep_time,
        "fixed_commitments": json.loads(preferences.fixed_commitments_json),
        "preferred_study_windows": json.loads(preferences.preferred_study_windows_json),
        "preferred_break_minutes": preferences.preferred_break_minutes,
        "max_study_block_minutes": preferences.max_study_block_minutes,
        "learner_notes": preferences.learner_notes,
    }


@router.get("/study-preferences")
def get_study_preferences(
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    preferences = db.get(StudentStudyPreferences, student.id)
    return {"preferences": _preferences_payload(preferences)}


@router.post("/study-preferences")
def save_study_preferences(
    payload: StudyPreferencesCreate,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    preferences = db.get(StudentStudyPreferences, student.id)
    values = {
        "timezone": payload.timezone,
        "preferred_wake_time": payload.preferred_wake_time,
        "preferred_sleep_time": payload.preferred_sleep_time,
        "fixed_commitments_json": json.dumps([item.model_dump() for item in payload.fixed_commitments], ensure_ascii=False),
        "preferred_study_windows_json": json.dumps([item.model_dump() for item in payload.preferred_study_windows], ensure_ascii=False),
        "preferred_break_minutes": payload.preferred_break_minutes,
        "max_study_block_minutes": payload.max_study_block_minutes,
        "learner_notes": payload.learner_notes,
    }
    if preferences is None:
        preferences = StudentStudyPreferences(user_id=student.id, **values)
        db.add(preferences)
    else:
        for key, value in values.items():
            setattr(preferences, key, value)
    db.commit()
    db.refresh(preferences)
    return {"preferences": _preferences_payload(preferences)}



class AssessmentStartRequest(BaseModel):
    node_id: str = Field(min_length=1, max_length=36)
    assessment_type: Literal["baseline", "practice", "delayed_recall"] = "practice"
    question_count: int = Field(default=5, ge=5, le=20)
    goal_id: str | None = Field(default=None, max_length=36)


class AssessmentSubmitRequest(BaseModel):
    answers: dict[str, str]

    @field_validator("answers")
    @classmethod
    def validate_answers(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) < 5 or len(value) > 20:
            raise ValueError("Submit between 5 and 20 answers.")
        if any(not key.strip() or not answer.strip() or len(answer) > 120 for key, answer in value.items()):
            raise ValueError("Every question must have a non-empty answer of at most 120 characters.")
        return value


@router.post("/diagnostics/attempts", status_code=201)
def create_diagnostic_attempt(
    payload: AssessmentStartRequest,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    from backend.app.curriculum.assessment import start_attempt

    try:
        attempt, questions = start_attempt(
            db,
            student=student,
            node_id=payload.node_id,
            assessment_type=payload.assessment_type,
            question_count=payload.question_count,
            goal_id=payload.goal_id,
        )
    except ValueError as exc:
        message = str(exc)
        status_code = 404 if "goal not found" in message.lower() else 409 if "available" in message else 422
        raise HTTPException(status_code, message) from exc
    node = db.get(CurriculumNode, payload.node_id)
    db.commit()
    return {
        "attempt_id": attempt.id,
        "status": attempt.status,
        "assessment_type": attempt.assessment_type,
        "question_count": attempt.question_count,
        "topic": node.title if node else None,
        "subject_code": node.subject_code if node else None,
        "grade_level": node.grade_level if node else None,
        "questions": questions,
        "note": "Answers are scored on the server. Mastery is not awarded from one attempt or study time.",
    }


@router.post("/diagnostics/attempts/{attempt_id}/submit")
def submit_diagnostic_attempt(
    attempt_id: str,
    payload: AssessmentSubmitRequest,
    student: StudentAccount = Depends(require_student_csrf),
    db: Session = Depends(get_db),
):
    from backend.app.curriculum.assessment import submit_attempt

    try:
        attempt, mastery = submit_attempt(
            db, student=student, attempt_id=attempt_id, answers=payload.answers,
        )
    except ValueError as exc:
        message = str(exc)
        status_code = 404 if "not found" in message.lower() else 409
        raise HTTPException(status_code, message) from exc
    db.commit()
    review_rows = db.execute(
        select(StudentAssessmentAnswer, CurriculumQuestion)
        .join(CurriculumQuestion, CurriculumQuestion.id == StudentAssessmentAnswer.question_id)
        .where(StudentAssessmentAnswer.attempt_id == attempt.id)
    ).all()
    answer_review = [{
        "question_id": answer.question_id,
        "selected_option": answer.selected_option,
        "is_correct": answer.is_correct,
        "correct_option": question.correct_option,
        "explanation": question.explanation,
    } for answer, question in review_rows]
    return {
        "attempt_id": attempt.id,
        "status": attempt.status,
        "correct_count": attempt.correct_count,
        "question_count": attempt.question_count,
        "score_percent": attempt.score_percent,
        "answer_review": answer_review,
        "topic_mastery": {
            "score": mastery.mastery_score,
            "evidence_count": mastery.evidence_count,
            "delayed_recall_count": mastery.delayed_recall_count,
            "status": mastery.status,
            "next_review_at": mastery.next_review_at.isoformat() if mastery.next_review_at else None,
            "algorithm_version": mastery.algorithm_version,
        },
        "note": "Mastery requires repeated evidence and a successful delayed-recall check; it is not based on time spent or chat volume.",
    }


@router.get("/diagnostics/mastery")
def list_topic_mastery(
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(StudentTopicMastery, CurriculumNode)
        .join(CurriculumNode, CurriculumNode.id == StudentTopicMastery.node_id)
        .where(StudentTopicMastery.user_id == student.id)
        .order_by(StudentTopicMastery.updated_at.desc())
        .limit(200)
    ).all()
    return {
        "mastery": [{
            "node_id": mastery.node_id,
            "topic": node.title,
            "subject_code": node.subject_code,
            "grade_level": node.grade_level,
            "mastery_score": mastery.mastery_score,
            "evidence_count": mastery.evidence_count,
            "delayed_recall_count": mastery.delayed_recall_count,
            "status": mastery.status,
            "last_assessed_at": mastery.last_assessed_at.isoformat() if mastery.last_assessed_at else None,
            "next_review_at": mastery.next_review_at.isoformat() if mastery.next_review_at else None,
            "algorithm_version": mastery.algorithm_version,
        } for mastery, node in rows],
        "ranking_enabled": False,
        "note": "Topic mastery is personal progress evidence, not a comparative student rank.",
    }



@router.get("/progress/overview")
def get_student_progress_overview(
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Private evidence summary; deliberately not a comparative rank."""
    now = datetime.now(timezone.utc)
    preferences = db.get(StudentStudyPreferences, student.id)
    timezone_name = preferences.timezone if preferences and preferences.timezone else "UTC"
    try:
        local_now = now.astimezone(ZoneInfo(timezone_name))
    except ZoneInfoNotFoundError:
        timezone_name = "UTC"
        local_now = now
    week_start = (local_now - timedelta(days=7)).astimezone(timezone.utc)
    goals = db.scalars(
        select(StudentGoal)
        .where(StudentGoal.user_id == student.id)
        .order_by(StudentGoal.updated_at.desc())
    ).all()
    records = db.scalars(
        select(StudentLearningRecord)
        .where(
            StudentLearningRecord.user_id == student.id,
            StudentLearningRecord.recorded_at >= week_start,
        )
        .order_by(StudentLearningRecord.recorded_at.desc())
        .limit(500)
    ).all()
    attempts = db.scalars(
        select(StudentAssessmentAttempt)
        .where(
            StudentAssessmentAttempt.user_id == student.id,
            StudentAssessmentAttempt.status == "completed",
            StudentAssessmentAttempt.completed_at >= week_start,
        )
        .order_by(StudentAssessmentAttempt.completed_at.desc())
        .limit(200)
    ).all()
    mastery_rows = db.execute(
        select(StudentTopicMastery, CurriculumNode)
        .join(CurriculumNode, CurriculumNode.id == StudentTopicMastery.node_id)
        .where(StudentTopicMastery.user_id == student.id)
    ).all()

    activity_breakdown: dict[str, int] = {}
    for record in records:
        activity_breakdown[record.activity_type] = activity_breakdown.get(record.activity_type, 0) + 1
    scores = [attempt.score_percent for attempt in attempts if attempt.score_percent is not None]
    mastery_counts: dict[str, int] = {}
    for mastery, _node in mastery_rows:
        mastery_counts[mastery.status] = mastery_counts.get(mastery.status, 0) + 1

    return {
        "generated_at": now.isoformat(),
        "period_days": 7,
        "reporting_timezone": timezone_name,
        "study_activity": {
            "sessions": len(records),
            "minutes": sum(record.duration_minutes for record in records),
            "activity_breakdown": activity_breakdown,
            "last_activity_at": records[0].recorded_at.isoformat() if records and records[0].recorded_at else None,
        },
        "assessments": {
            "completed": len(attempts),
            "average_score_percent": round(sum(scores) / len(scores), 1) if scores else None,
            "delayed_recall_count": sum(1 for item in attempts if item.assessment_type == "delayed_recall"),
        },
        "topic_mastery": {
            "assessed_topics": len(mastery_rows),
            "status_counts": mastery_counts,
            "topics": [{
                "node_id": mastery.node_id,
                "topic": node.title,
                "subject_code": node.subject_code,
                "mastery_score": mastery.mastery_score,
                "evidence_count": mastery.evidence_count,
                "status": mastery.status,
                "next_review_at": mastery.next_review_at.isoformat() if mastery.next_review_at else None,
            } for mastery, node in mastery_rows],
        },
        "goals": [{
            "id": goal.id,
            "title": goal.title,
            "pathway": goal.pathway,
            "target_program": goal.target_program,
            "target_exam": goal.target_exam,
            "target_date": goal.target_date.isoformat(),
            "days_remaining": max(0, (goal.target_date - local_now.date()).days),
            "weekly_study_hours": goal.weekly_study_hours,
            "status": goal.status,
            "plan_status": "awaiting_verified_curriculum",
        } for goal in goals],
        "routine_preferences_configured": bool(
            preferences and (
                preferences.timezone or preferences.preferred_wake_time
                or preferences.preferred_sleep_time
                or preferences.fixed_commitments_json != "[]"
                or preferences.preferred_study_windows_json != "[]"
            )
        ),
        "ranking_enabled": False,
        "interpretation": {
            "study_time_is_activity_evidence_not_mastery": True,
            "mastery_uses_server_scored_assessments_and_delayed_recall": True,
            "comparative_rank_is_not_available": True,
        },
    }
