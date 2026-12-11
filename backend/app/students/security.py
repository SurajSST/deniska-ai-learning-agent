import hashlib
import hmac
import secrets
import time

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.students.database import get_db
from backend.app.students.models import StudentAccount, StudentSession

STUDENT_SESSION_COOKIE = "deniska_student_session"
SESSION_TTL_SECONDS = 14 * 24 * 60 * 60
PASSWORD_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return "pbkdf2_sha256$" + str(PASSWORD_ITERATIONS) + "$" + salt.hex() + "$" + digest.hex()


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, rounds, salt_hex, digest_hex = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(actual.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_student_session(db: Session, student: StudentAccount) -> tuple[str, str, int]:
    now = int(time.time())
    db.query(StudentSession).filter(StudentSession.expires_at <= now).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    expires = now + SESSION_TTL_SECONDS
    db.add(StudentSession(token_hash=token_digest(token), user_id=student.id, csrf_token=csrf, expires_at=expires, created_at=now))
    db.commit()
    return token, csrf, expires


def allowed_origins() -> set[str]:
    configured = settings.frontend_origins or ""
    return {item.strip().rstrip("/") for item in configured.split(",") if item.strip()}


def validate_student_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        if settings.app_env.lower() in {"production", "prod"}:
            raise HTTPException(403, "A valid website origin is required.")
        return
    if origin.rstrip("/") not in allowed_origins():
        raise HTTPException(403, "This website is not allowed to access student accounts.")


def get_current_student(request: Request, db: Session = Depends(get_db)) -> StudentAccount:
    token = request.cookies.get(STUDENT_SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Please sign in to your student account.")
    record = db.scalar(select(StudentSession).where(StudentSession.token_hash == token_digest(token)))
    if record is None or record.expires_at <= int(time.time()):
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    student = db.get(StudentAccount, record.user_id)
    if student is None or not student.is_active:
        raise HTTPException(401, "This student account is unavailable.")
    request.state.student_csrf = record.csrf_token
    request.state.student_session_hash = record.token_hash
    return student


def require_student_csrf(request: Request, student: StudentAccount = Depends(get_current_student)) -> StudentAccount:
    validate_student_origin(request)
    supplied = request.headers.get("x-csrf-token", "")
    expected = getattr(request.state, "student_csrf", "")
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(403, "A valid student CSRF token is required.")
    return student


def set_student_cookie(response, token: str) -> None:
    response.set_cookie(key=STUDENT_SESSION_COOKIE, value=token, max_age=SESSION_TTL_SECONDS,
                        httponly=True, secure=settings.app_env.lower() in {"production", "prod"}, samesite="lax", path="/")


def clear_student_cookie(response) -> None:
    response.delete_cookie(key=STUDENT_SESSION_COOKIE, path="/", secure=settings.app_env.lower() in {"production", "prod"},
                            httponly=True, samesite="lax")


def student_profile(student: StudentAccount) -> dict:
    import json
    try:
        subjects = json.loads(student.subjects_json)
    except (ValueError, TypeError):
        subjects = []
    return {
        "id": student.id, "email": student.email, "name": student.display_name,
        "grade": student.grade, "target": student.target, "subjects": subjects,
        "hours": student.daily_hours,
        "created_at": student.created_at.isoformat() if student.created_at else None,
    }
