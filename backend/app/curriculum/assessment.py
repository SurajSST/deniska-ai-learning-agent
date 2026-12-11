from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.students.models import (
    CurriculumNode, CurriculumPassage, CurriculumQuestion, CurriculumSource,
    StudentAccount, StudentAssessmentAnswer, StudentAssessmentAttempt,
    StudentGoal, StudentTopicMastery,
)


def create_question(
    db: Session,
    *,
    source_id: str,
    node_id: str,
    passage_id: str,
    question_type: str,
    prompt: str,
    options: list[str],
    correct_option: str,
    explanation: str = "",
    difficulty: str = "medium",
) -> CurriculumQuestion:
    source = db.get(CurriculumSource, source_id)
    node = db.get(CurriculumNode, node_id)
    passage = db.get(CurriculumPassage, passage_id)
    if source is None or node is None or passage is None:
        raise ValueError("Question source, topic node and cited passage must exist.")
    if node.source_id != source_id or passage.source_id != source_id or passage.node_id not in {None, node_id}:
        raise ValueError("Question, topic and citation must belong to the same source and topic.")
    if question_type not in {"mcq_single", "true_false"}:
        raise ValueError("Only single-answer multiple-choice and true/false questions are supported.")
    clean_options = list(dict.fromkeys(item.strip() for item in options if item.strip()))
    if len(clean_options) < 2 or len(clean_options) > 6:
        raise ValueError("A question must have between 2 and 6 unique answer options.")
    if correct_option not in clean_options:
        raise ValueError("The correct answer must exactly match one of the answer options.")
    if question_type == "true_false" and {item.casefold() for item in clean_options} != {"true", "false"}:
        raise ValueError("True/false questions must use exactly True and False options.")
    if difficulty not in {"easy", "medium", "hard"}:
        raise ValueError("Difficulty must be easy, medium or hard.")
    item = CurriculumQuestion(
        source_id=source_id,
        node_id=node_id,
        passage_id=passage_id,
        question_type=question_type,
        prompt=prompt.strip(),
        options_json=json.dumps(clean_options, ensure_ascii=False),
        correct_option=correct_option,
        explanation=explanation.strip(),
        difficulty=difficulty,
        verification_status="unreviewed",
    )
    db.add(item)
    db.flush()
    return item


def verify_question(db: Session, question_id: str, *, reviewer: str, review_note: str = "") -> CurriculumQuestion:
    question = db.get(CurriculumQuestion, question_id)
    if question is None:
        raise ValueError("Curriculum question does not exist.")
    source = db.get(CurriculumSource, question.source_id)
    node = db.get(CurriculumNode, question.node_id)
    passage = db.get(CurriculumPassage, question.passage_id) if question.passage_id else None
    if source is None or source.verification_status != "verified" or source.ingestion_status not in {"reviewed", "complete"}:
        raise ValueError("The question's source version must be published before question verification.")
    if node is None or node.verification_status != "verified":
        raise ValueError("The mapped curriculum topic must be verified before question verification.")
    if passage is None or passage.verification_status != "verified":
        raise ValueError("A verified page citation is required before question verification.")
    question.verification_status = "verified"
    question.reviewer = reviewer.strip()[:160]
    question.review_note = review_note.strip()[:2000]
    question.reviewed_at = datetime.now(timezone.utc)
    db.flush()
    return question


def _public_question(question: CurriculumQuestion, passage: CurriculumPassage, source: CurriculumSource) -> dict:
    node = None
    return {
        "id": question.id,
        "question_type": question.question_type,
        "prompt": question.prompt,
        "options": json.loads(question.options_json),
        "difficulty": question.difficulty,
        "citation": {
            "issuer": source.issuer,
            "title": source.title,
            "version": source.version_label,
            "url": source.source_url,
            "page_start": passage.page_start,
            "page_end": passage.page_end,
            "section": passage.section_label,
        },
    }


def start_attempt(
    db: Session,
    *,
    student: StudentAccount,
    node_id: str,
    assessment_type: str,
    question_count: int,
    goal_id: str | None = None,
) -> tuple[StudentAssessmentAttempt, list[dict]]:
    if assessment_type not in {"baseline", "practice", "delayed_recall"}:
        raise ValueError("Assessment type must be baseline, practice or delayed_recall.")
    if question_count < 5 or question_count > 20:
        raise ValueError("Choose between 5 and 20 questions.")
    node = db.get(CurriculumNode, node_id)
    if node is None or node.verification_status != "verified":
        raise ValueError("Choose a verified curriculum topic.")
    source = db.get(CurriculumSource, node.source_id)
    if source is None or source.verification_status != "verified" or source.ingestion_status not in {"reviewed", "complete"}:
        raise ValueError("This curriculum source is not published.")
    if goal_id:
        goal = db.scalar(select(StudentGoal).where(StudentGoal.id == goal_id, StudentGoal.user_id == student.id))
        if goal is None:
            raise ValueError("Learning goal not found.")

    rows = db.execute(
        select(CurriculumQuestion, CurriculumPassage, CurriculumSource)
        .join(CurriculumSource, CurriculumSource.id == CurriculumQuestion.source_id)
        .join(CurriculumNode, CurriculumNode.id == CurriculumQuestion.node_id)
        .join(CurriculumPassage, CurriculumPassage.id == CurriculumQuestion.passage_id)
        .where(
            CurriculumQuestion.node_id == node_id,
            CurriculumQuestion.verification_status == "verified",
            CurriculumNode.verification_status == "verified",
            CurriculumPassage.verification_status == "verified",
            CurriculumSource.verification_status == "verified",
            CurriculumSource.ingestion_status.in_({"reviewed", "complete"}),
        )
        .limit(100)
    ).all()
    if len(rows) < question_count:
        raise ValueError(f"Only {len(rows)} verified questions are available for this topic; {question_count} are required.")
    random.shuffle(rows)
    selected = rows[:question_count]
    questions = [_public_question(question, passage, source_item) for question, passage, source_item in selected]
    attempt = StudentAssessmentAttempt(
        user_id=student.id,
        goal_id=goal_id,
        source_id=source.id,
        node_id=node_id,
        assessment_type=assessment_type,
        status="open",
        question_count=question_count,
        question_ids_json=json.dumps([question["id"] for question in questions]),
    )
    db.add(attempt)
    db.flush()
    return attempt, questions


def _aware_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def calculate_topic_mastery(attempts: list[StudentAssessmentAttempt], now: datetime | None = None) -> dict:
    now = _aware_utc(now or datetime.now(timezone.utc))
    valid = [item for item in attempts if item.status == "completed" and item.score_percent is not None and item.completed_at]
    if not valid:
        return {
            "mastery_score": None,
            "evidence_count": 0,
            "delayed_recall_count": 0,
            "status": "insufficient_evidence",
            "next_review_at": now + timedelta(days=1),
        }
    weighted_total = 0.0
    total_weight = 0.0
    delayed_recall_count = 0
    delayed_recall_passed = False
    for attempt in valid:
        completed = _aware_utc(attempt.completed_at)
        age_days = max(0.0, (now - completed).total_seconds() / 86400)
        weight = math.exp(-age_days / 30.0)
        weighted_total += float(attempt.score_percent) * weight
        total_weight += weight
        if attempt.assessment_type == "delayed_recall":
            delayed_recall_count += 1
            delayed_recall_passed = delayed_recall_passed or attempt.score_percent >= 80
    score = round(weighted_total / total_weight, 1) if total_weight else None
    if len(valid) < 3:
        status = "insufficient_evidence"
        review_days = 1
    elif score is not None and score >= 85 and delayed_recall_passed:
        status = "mastered"
        review_days = 7
    elif score is not None and score < 60:
        status = "needs_review"
        review_days = 1
    elif score is not None and score >= 70:
        status = "developing"
        review_days = 3
    else:
        status = "learning"
        review_days = 2
    return {
        "mastery_score": score,
        "evidence_count": len(valid),
        "delayed_recall_count": delayed_recall_count,
        "status": status,
        "next_review_at": now + timedelta(days=review_days),
    }


def refresh_topic_mastery(
    db: Session,
    *,
    user_id: str,
    node_id: str,
    now: datetime | None = None,
) -> StudentTopicMastery:
    attempts = db.scalars(
        select(StudentAssessmentAttempt)
        .where(
            StudentAssessmentAttempt.user_id == user_id,
            StudentAssessmentAttempt.node_id == node_id,
            StudentAssessmentAttempt.status == "completed",
            StudentAssessmentAttempt.score_percent.is_not(None),
        )
        .order_by(StudentAssessmentAttempt.completed_at.desc())
        .limit(10)
    ).all()
    result = calculate_topic_mastery(attempts, now=now)
    mastery = db.scalar(select(StudentTopicMastery).where(
        StudentTopicMastery.user_id == user_id,
        StudentTopicMastery.node_id == node_id,
    ))
    if mastery is None:
        mastery = StudentTopicMastery(user_id=user_id, node_id=node_id)
        db.add(mastery)
    mastery.mastery_score = result["mastery_score"]
    mastery.evidence_count = result["evidence_count"]
    mastery.delayed_recall_count = result["delayed_recall_count"]
    mastery.status = result["status"]
    mastery.last_assessed_at = max((_aware_utc(item.completed_at) for item in attempts if item.completed_at), default=None)
    mastery.next_review_at = result["next_review_at"]
    mastery.algorithm_version = "recency-recall-v1"
    db.flush()
    return mastery


def submit_attempt(
    db: Session,
    *,
    student: StudentAccount,
    attempt_id: str,
    answers: dict[str, str],
) -> tuple[StudentAssessmentAttempt, StudentTopicMastery]:
    attempt = db.scalar(select(StudentAssessmentAttempt).where(
        StudentAssessmentAttempt.id == attempt_id,
        StudentAssessmentAttempt.user_id == student.id,
    ))
    if attempt is None:
        raise ValueError("Assessment attempt not found.")
    if attempt.status != "open":
        raise ValueError("This assessment has already been submitted.")
    question_ids = json.loads(attempt.question_ids_json)
    if set(answers) != set(question_ids):
        raise ValueError("Submit one answer for every question in this attempt.")
    questions = db.scalars(select(CurriculumQuestion).where(CurriculumQuestion.id.in_(question_ids))).all()
    by_id = {question.id: question for question in questions}
    if set(by_id) != set(question_ids):
        raise ValueError("One or more assessment questions are no longer available.")
    correct = 0
    for question_id in question_ids:
        question = by_id[question_id]
        selected = answers[question_id].strip()
        is_correct = selected.casefold() == question.correct_option.casefold()
        correct += int(is_correct)
        db.add(StudentAssessmentAnswer(
            attempt_id=attempt.id,
            question_id=question_id,
            selected_option=selected,
            is_correct=is_correct,
        ))
    attempt.correct_count = correct
    attempt.score_percent = round(correct * 100 / len(question_ids))
    attempt.status = "completed"
    attempt.completed_at = datetime.now(timezone.utc)
    mastery = refresh_topic_mastery(db, user_id=student.id, node_id=attempt.node_id)
    db.flush()
    return attempt, mastery
