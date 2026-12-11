import math
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.students.models import StudentAccount, StudentDailyUsage

DEFAULT_DAILY_REQUEST_LIMIT = 20
DEFAULT_DAILY_TOKEN_LIMIT = 20_000
MAX_OUTPUT_TOKENS = 1200


def quota_limits() -> tuple[int, int]:
    return (
        max(1, settings.student_daily_ai_requests or DEFAULT_DAILY_REQUEST_LIMIT),
        max(1000, settings.student_daily_token_budget or DEFAULT_DAILY_TOKEN_LIMIT),
    )


def reserve_ai_usage(db: Session, student: StudentAccount, estimated_input_chars: int) -> dict:
    db.scalar(select(StudentAccount).where(StudentAccount.id == student.id).with_for_update())
    today = datetime.now(timezone.utc).date()
    row = db.scalar(select(StudentDailyUsage).where(
        StudentDailyUsage.user_id == student.id, StudentDailyUsage.usage_date == today,
    ).with_for_update())
    request_limit, token_limit = quota_limits()
    estimated_tokens = math.ceil(max(1, estimated_input_chars) / 4) + MAX_OUTPUT_TOKENS
    if row is None:
        row = StudentDailyUsage(user_id=student.id, usage_date=today, ai_requests=0, estimated_tokens=0)
        db.add(row)
        db.flush()
    if row.ai_requests >= request_limit or row.estimated_tokens + estimated_tokens > token_limit:
        raise HTTPException(429, {
            "message": "You have reached today's AI study allowance. Your allowance resets at 00:00 UTC.",
            "requests_used": row.ai_requests, "requests_limit": request_limit,
            "estimated_tokens_used": row.estimated_tokens, "estimated_tokens_limit": token_limit,
            "requests_remaining": max(0, request_limit - row.ai_requests),
        })
    row.ai_requests += 1
    row.estimated_tokens += estimated_tokens
    db.commit()
    return {
        "requests_used": row.ai_requests, "requests_limit": request_limit,
        "requests_remaining": max(0, request_limit - row.ai_requests),
        "estimated_tokens_reserved": estimated_tokens, "estimated_tokens_used": row.estimated_tokens,
        "estimated_tokens_limit": token_limit, "reset_at_utc": "00:00",
    }


def read_ai_usage(db: Session, student: StudentAccount) -> dict:
    today = datetime.now(timezone.utc).date()
    row = db.scalar(select(StudentDailyUsage).where(
        StudentDailyUsage.user_id == student.id, StudentDailyUsage.usage_date == today,
    ))
    request_limit, token_limit = quota_limits()
    used_requests = row.ai_requests if row else 0
    used_tokens = row.estimated_tokens if row else 0
    return {
        "requests_used": used_requests, "requests_limit": request_limit,
        "requests_remaining": max(0, request_limit - used_requests),
        "estimated_tokens_used": used_tokens, "estimated_tokens_limit": token_limit,
        "reset_at_utc": "00:00",
    }
