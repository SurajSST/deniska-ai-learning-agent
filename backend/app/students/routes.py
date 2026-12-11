from __future__ import annotations

import hashlib
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.students.database import get_db
from backend.app.core.client_ip import client_ip_for_rate_limit
from backend.app.students.models import StudentAccount, StudentLoginAttempt, StudentSession
from backend.app.students.quotas import read_ai_usage
from backend.app.students.security import (
    STUDENT_SESSION_COOKIE, clear_student_cookie, get_current_student,
    hash_password, issue_student_session, require_student_csrf,
    set_student_cookie, student_profile, token_digest, validate_student_origin,
)

router = APIRouter(prefix="/student/auth", tags=["student-auth"])
def _rate_limit(db: Session, request: Request, action: str) -> None:
    # Persist rate-limit counters so serverless cold starts cannot reset them.
    client_ip = client_ip_for_rate_limit(request)
    key = hashlib.sha256((action + ":" + client_ip).encode("utf-8")).hexdigest()
    now = int(time.time())
    expired = StudentLoginAttempt.window_started_at < now - 900
    values = {"ip_hash": key, "window_started_at": now, "attempts": 1}
    dialect = db.get_bind().dialect.name
    insert = pg_insert if dialect == "postgresql" else sqlite_insert
    statement = insert(StudentLoginAttempt).values(**values).on_conflict_do_update(
        index_elements=[StudentLoginAttempt.ip_hash],
        set_={
            "window_started_at": case((expired, now), else_=StudentLoginAttempt.window_started_at),
            "attempts": case((expired, 1), else_=StudentLoginAttempt.attempts + 1),
        },
    ).returning(StudentLoginAttempt.attempts)
    attempts = db.execute(statement).scalar_one()
    db.commit()
    maximum = 5 if action == "register" else 10
    if attempts > maximum:
        raise HTTPException(429, "Too many account attempts. Please wait and try again.")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=2, max_length=60)
    grade: str = Field(default="Grade 11 Science", max_length=80)
    target: str = Field(default="", max_length=160)
    subjects: list[str] = Field(default_factory=list, max_length=10)
    hours: int = Field(default=2, ge=1, le=8)

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter a display name with at least two characters.")
        return value

    @field_validator("subjects")
    @classmethod
    def clean_subjects(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(" ".join(str(v).split())[:50] for v in values if str(v).strip()))[:10]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=60)
    grade: str = Field(max_length=80)
    target: str = Field(default="", max_length=160)
    subjects: list[str] = Field(default_factory=list, max_length=10)
    hours: int = Field(ge=1, le=8)

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter a display name with at least two characters.")
        return value

    @field_validator("subjects")
    @classmethod
    def clean_subjects(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(" ".join(str(v).split())[:50] for v in values if str(v).strip()))[:10]


def _auth_payload(db: Session, student: StudentAccount, csrf: str) -> dict:
    return {"student": student_profile(student), "csrf_token": csrf, "usage": read_ai_usage(db, student)}


@router.post("/register")
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    validate_student_origin(request)
    _rate_limit(db, request, "register")
    email = str(payload.email).lower().strip()
    student = StudentAccount(
        email=email, password_hash=hash_password(payload.password),
        display_name=payload.display_name, grade=payload.grade,
        target=payload.target, subjects_json=json.dumps(payload.subjects),
        daily_hours=payload.hours,
    )
    db.add(student)
    try:
        db.commit()
        db.refresh(student)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.") from exc
    token, csrf, _ = issue_student_session(db, student)
    set_student_cookie(response, token)
    return _auth_payload(db, student, csrf)


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    validate_student_origin(request)
    _rate_limit(db, request, "login")
    email = str(payload.email).lower().strip()
    student = db.scalar(select(StudentAccount).where(StudentAccount.email == email))
    # A constant-shape failure response avoids confirming whether an email exists.
    if student is None or not student.is_active:
        from backend.app.students.security import verify_password
        verify_password(payload.password, "pbkdf2_sha256$310000$" + ("00" * 16) + "$" + ("00" * 32))
        raise HTTPException(401, "Email or password is incorrect.")
    from backend.app.students.security import verify_password
    if not verify_password(payload.password, student.password_hash):
        raise HTTPException(401, "Email or password is incorrect.")
    token, csrf, _ = issue_student_session(db, student)
    set_student_cookie(response, token)
    return _auth_payload(db, student, csrf)


@router.get("/me")
def me(request: Request, student: StudentAccount = Depends(get_current_student), db: Session = Depends(get_db)):
    session = db.get(StudentSession, getattr(request.state, "student_session_hash", ""))
    if session is None or session.expires_at <= int(time.time()):
        raise HTTPException(401, "Please sign in again.")
    return _auth_payload(db, student, session.csrf_token)


@router.patch("/profile")
def update_profile(payload: ProfileRequest, student: StudentAccount = Depends(require_student_csrf), db: Session = Depends(get_db)):
    student.display_name = " ".join(payload.display_name.split())
    student.grade = payload.grade
    student.target = payload.target
    student.subjects_json = json.dumps(list(dict.fromkeys(payload.subjects))[:10])
    student.daily_hours = payload.hours
    db.commit()
    return {"student": student_profile(student)}


@router.post("/logout")
def logout(request: Request, response: Response, student: StudentAccount = Depends(require_student_csrf), db: Session = Depends(get_db)):
    token_hash = getattr(request.state, "student_session_hash", "")
    if token_hash:
        db.query(StudentSession).filter(StudentSession.token_hash == token_hash).delete(synchronize_session=False)
        db.commit()
    clear_student_cookie(response)
    return {"ok": True}
