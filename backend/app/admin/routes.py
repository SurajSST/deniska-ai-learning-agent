from datetime import datetime, timezone
import json
from ipaddress import ip_address
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, model_validator

from backend.app.admin.auth import (
    SESSION_COOKIE,
    credentials_match,
    login_rate_limiter,
    require_admin_session,
    validate_csrf,
    validate_same_origin,
)
from backend.app.agent.prompts import SYSTEM_PROMPT
from backend.app.core.admin_store import AdminSession, AdminStore, get_admin_store
from backend.app.core.config import settings
from backend.app.core.client_ip import client_ip_for_rate_limit
from backend.app.students.database import get_db
from backend.app.students.models import CurriculumCoverageSection, CurriculumIngestionIssue, CurriculumNode, CurriculumPassage, CurriculumQuestion, CurriculumSource, CurriculumTerm

router = APIRouter(tags=["private admin"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=1024)


class AdminSettings(BaseModel):
    provider: Literal["disabled", "gemini", "openai", "local"] = "disabled"
    model: str = Field(default="", max_length=120)
    base_url: str = Field(default="", max_length=500)
    system_prompt: str = Field(default=SYSTEM_PROMPT, min_length=1, max_length=12000)
    language: Literal["en", "ne", "mixed"] = "mixed"
    voice: str = Field(default="", max_length=80)
    context_limit: int = Field(default=4000, ge=256, le=32000)

    @model_validator(mode="after")
    def validate_provider_endpoint(self):
        value = self.base_url.strip()
        if not value:
            return self
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Enter a valid provider base URL without credentials, query, or fragment.")

        if self.provider == "local":
            host = parsed.hostname.lower()
            is_loopback = host == "localhost"
            try:
                is_loopback = is_loopback or ip_address(host).is_loopback
            except ValueError:
                pass
            if not is_loopback:
                raise ValueError("Local Ollama endpoints must use localhost or a loopback IP.")
        elif self.provider in {"openai", "gemini"}:
            if parsed.scheme != "https":
                raise ValueError("Cloud provider endpoints must use HTTPS.")
            try:
                endpoint_ip = ip_address(parsed.hostname)
            except ValueError:
                endpoint_ip = None
            if endpoint_ip is not None and not endpoint_ip.is_global:
                raise ValueError("Cloud provider endpoint IPs must be globally routable.")
        return self


@router.post("/admin/auth/login")
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    store: AdminStore = Depends(get_admin_store),
):
    validate_same_origin(request)
    ip = client_ip_for_rate_limit(request)
    retry = login_rate_limiter.check(ip)
    if retry:
        raise HTTPException(
            429,
            "Too many login attempts. Try again shortly.",
            headers={"Retry-After": str(retry)},
        )
    if not credentials_match(payload.username, payload.password):
        raise HTTPException(401, "Invalid username or password.")
    login_rate_limiter.reset(ip)
    token, _ = store.create_session()
    store.log_action("login.succeeded")
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=12 * 3600,
        httponly=True,
        secure=settings.app_env.lower() in {"production", "prod"},
        samesite="strict",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"status": "authenticated"}


@router.post("/admin/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
):
    validate_csrf(request, session)
    store.delete_session(request.cookies.get(SESSION_COOKIE))
    store.log_action("logout")
    response.status_code = status.HTTP_204_NO_CONTENT
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=settings.app_env.lower() in {"production", "prod"},
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/admin/session")
async def admin_session(session: AdminSession = Depends(require_admin_session)):
    return {"status": "authenticated", "csrf_token": session.csrf_token}


@router.get("/admin/settings")
async def get_settings(
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
):
    config = AdminSettings.model_validate(
        store.read_settings(AdminSettings().model_dump())
    )
    return {"settings": config, "csrf_token": session.csrf_token}


@router.get("/admin/audit")
async def get_audit(
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
):
    return {"events": store.list_audit()}


@router.put("/admin/settings", response_model=AdminSettings)
async def update_settings(
    payload: AdminSettings,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
):
    validate_csrf(request, session)
    store.write_settings(payload.model_dump())
    store.log_action("settings.updated")
    return payload



class CurriculumPassageImport(BaseModel):
    source_id: str = Field(min_length=1, max_length=36)
    node_id: str | None = Field(default=None, max_length=36)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    section_label: str = Field(default="", max_length=300)
    language: str = Field(default="ne", max_length=20)
    content_text: str = Field(min_length=1, max_length=30000)


class CurriculumTermImport(BaseModel):
    source_id: str = Field(min_length=1, max_length=36)
    node_id: str | None = Field(default=None, max_length=36)
    passage_id: str | None = Field(default=None, max_length=36)
    term: str = Field(min_length=1, max_length=240)
    definition: str = Field(min_length=1, max_length=5000)
    language: str = Field(default="en", max_length=20)
    equivalents: list[str] = Field(default_factory=list, max_length=20)


@router.get("/admin/curriculum/sources")
async def list_curriculum_sources(
    session: AdminSession = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    sources = db.scalars(select(CurriculumSource).order_by(CurriculumSource.framework, CurriculumSource.title)).all()
    return {
        "sources": [{
            "id": item.id,
            "source_key": item.source_key,
            "issuer": item.issuer,
            "title": item.title,
            "source_url": item.source_url,
            "framework": item.framework,
            "version_label": item.version_label,
            "ingestion_status": item.ingestion_status,
            "verification_status": item.verification_status,
            "reviewer": item.reviewer,
        } for item in sources],
        "count": len(sources),
    }


@router.post("/admin/curriculum/sources/sync")
async def sync_curriculum_sources(
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    from backend.app.curriculum.registry_service import sync_discovered_sources

    result = sync_discovered_sources(db)
    store.log_action("curriculum.sources.synced")
    return result


@router.post("/admin/curriculum/passages", status_code=201)
async def import_curriculum_passage(
    payload: CurriculumPassageImport,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    from backend.app.curriculum.retrieval import ingest_passage

    try:
        passage, created = ingest_passage(db, **payload.model_dump())
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    store.log_action("curriculum.passage.imported")
    return {
        "id": passage.id,
        "created": created,
        "verification_status": passage.verification_status,
        "page_start": passage.page_start,
        "page_end": passage.page_end,
        "content_sha256": passage.content_sha256,
    }


@router.post("/admin/curriculum/terms", status_code=201)
async def import_curriculum_term(
    payload: CurriculumTermImport,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    from backend.app.curriculum.retrieval import ingest_term

    try:
        term, created = ingest_term(db, **payload.model_dump())
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    store.log_action("curriculum.term.imported")
    return {
        "id": term.id,
        "created": created,
        "term": term.term,
        "verification_status": term.verification_status,
    }



class CurriculumCoverageSectionCreate(BaseModel):
    source_id: str = Field(min_length=1, max_length=36)
    section_key: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=300)
    required: bool = True
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)


class CurriculumReviewRequest(BaseModel):
    reviewer: str = Field(min_length=2, max_length=160)
    review_note: str = Field(default="", max_length=2000)


class CurriculumPublishRequest(CurriculumReviewRequest):
    source_id: str = Field(min_length=1, max_length=36)


@router.post("/admin/curriculum/coverage-sections", status_code=201)
async def add_curriculum_coverage_section(
    payload: CurriculumCoverageSectionCreate,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    if db.get(CurriculumSource, payload.source_id) is None:
        raise HTTPException(404, "Curriculum source not found.")
    existing = db.scalar(select(CurriculumCoverageSection).where(
        CurriculumCoverageSection.source_id == payload.source_id,
        CurriculumCoverageSection.section_key == payload.section_key,
    ))
    if existing:
        raise HTTPException(409, "This coverage section is already registered.")
    if payload.page_start and payload.page_end and payload.page_end < payload.page_start:
        raise HTTPException(422, "Coverage section page range is invalid.")
    item = CurriculumCoverageSection(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    store.log_action("curriculum.coverage_section.added")
    return {"id": item.id, "section_key": item.section_key, "manifest_verified": item.manifest_verified}


@router.post("/admin/curriculum/coverage-sections/{section_id}/verify")
async def verify_curriculum_coverage_section(
    section_id: str,
    payload: CurriculumReviewRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    item = db.get(CurriculumCoverageSection, section_id)
    if item is None:
        raise HTTPException(404, "Coverage section not found.")
    from backend.app.curriculum.publication import verify_coverage_section

    verify_coverage_section(item, reviewer=payload.reviewer, review_note=payload.review_note)
    db.commit()
    store.log_action("curriculum.coverage_section.verified")
    return {"id": item.id, "manifest_verified": item.manifest_verified, "reviewer": item.reviewer}


@router.post("/admin/curriculum/nodes/{node_id}/verify")
async def verify_curriculum_node(
    node_id: str,
    payload: CurriculumReviewRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    item = db.get(CurriculumNode, node_id)
    if item is None:
        raise HTTPException(404, "Curriculum node not found.")
    from backend.app.curriculum.publication import review_record

    review_record(item, reviewer=payload.reviewer, review_note=payload.review_note)
    db.commit()
    store.log_action("curriculum.node.verified")
    return {"id": item.id, "verification_status": item.verification_status, "reviewer": item.reviewer}


@router.post("/admin/curriculum/passages/{passage_id}/verify")
async def verify_curriculum_passage(
    passage_id: str,
    payload: CurriculumReviewRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    item = db.get(CurriculumPassage, passage_id)
    if item is None:
        raise HTTPException(404, "Curriculum passage not found.")
    from backend.app.curriculum.publication import review_record

    review_record(item, reviewer=payload.reviewer, review_note=payload.review_note)
    db.commit()
    store.log_action("curriculum.passage.verified")
    return {"id": item.id, "verification_status": item.verification_status, "reviewer": item.reviewer}


@router.post("/admin/curriculum/terms/{term_id}/verify")
async def verify_curriculum_term(
    term_id: str,
    payload: CurriculumReviewRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    item = db.get(CurriculumTerm, term_id)
    if item is None:
        raise HTTPException(404, "Curriculum vocabulary term not found.")
    from backend.app.curriculum.publication import review_record

    review_record(item, reviewer=payload.reviewer, review_note=payload.review_note)
    db.commit()
    store.log_action("curriculum.term.verified")
    return {"id": item.id, "verification_status": item.verification_status, "reviewer": item.reviewer}


@router.post("/admin/curriculum/sources/publish")
async def publish_curriculum_source(
    payload: CurriculumPublishRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    from backend.app.curriculum.publication import publish_source

    try:
        result = publish_source(
            db,
            source_id=payload.source_id,
            reviewer=payload.reviewer,
            review_note=payload.review_note,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    store.log_action("curriculum.source.publication_checked")
    return result



@router.post("/admin/curriculum/sources/{source_id}/pdf")
async def upload_curriculum_pdf(
    source_id: str,
    request: Request,
    file: UploadFile = File(...),
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    if file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(415, "Upload a PDF document.")
    from backend.app.curriculum.pdf_ingestion import MAX_PDF_BYTES, ingest_pdf_bytes

    pdf_bytes = await file.read(MAX_PDF_BYTES + 1)
    await file.close()
    try:
        result = ingest_pdf_bytes(db, source_id=source_id, pdf_bytes=pdf_bytes)
        db.commit()
    except ValueError as exc:
        db.rollback()
        message = str(exc)
        status_code = 409 if "different PDF" in message or "immutable" in message else 422
        raise HTTPException(status_code, message) from exc
    store.log_action("curriculum.pdf.extracted")
    return result



@router.post("/admin/curriculum/issues/{issue_id}/resolve")
async def resolve_curriculum_ingestion_issue(
    issue_id: str,
    payload: CurriculumReviewRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    issue = db.get(CurriculumIngestionIssue, issue_id)
    if issue is None:
        raise HTTPException(404, "Curriculum ingestion issue not found.")
    if issue.issue_type == "ocr_required":
        passage = db.scalar(select(CurriculumPassage).where(
            CurriculumPassage.source_id == issue.source_id,
            CurriculumPassage.page_start <= issue.page_number,
            CurriculumPassage.page_end >= issue.page_number,
            CurriculumPassage.verification_status == "verified",
        ))
        if passage is None:
            raise HTTPException(409, "Import and verify OCR text for this page before resolving the issue.")
    issue.resolved = True
    issue.reviewer = payload.reviewer.strip()
    issue.review_note = payload.review_note.strip()
    issue.resolved_at = datetime.now(timezone.utc)
    db.commit()
    store.log_action("curriculum.ingestion_issue.resolved")
    return {"id": issue.id, "resolved": issue.resolved, "reviewer": issue.reviewer}



class CurriculumQuestionCreate(BaseModel):
    source_id: str = Field(min_length=1, max_length=36)
    node_id: str = Field(min_length=1, max_length=36)
    passage_id: str = Field(min_length=1, max_length=36)
    question_type: Literal["mcq_single", "true_false"] = "mcq_single"
    prompt: str = Field(min_length=5, max_length=2000)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_option: str = Field(min_length=1, max_length=120)
    explanation: str = Field(default="", max_length=3000)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


@router.post("/admin/curriculum/questions", status_code=201)
async def add_curriculum_question(
    payload: CurriculumQuestionCreate,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    from backend.app.curriculum.assessment import create_question

    try:
        item = create_question(db, **payload.model_dump())
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    store.log_action("curriculum.question.created")
    return {
        "id": item.id,
        "verification_status": item.verification_status,
        "node_id": item.node_id,
        "question_type": item.question_type,
    }


@router.get("/admin/curriculum/questions")
async def list_curriculum_questions(
    verification_status: Literal["unreviewed", "verified"] | None = None,
    session: AdminSession = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    query = select(CurriculumQuestion).order_by(CurriculumQuestion.created_at.desc()).limit(200)
    if verification_status:
        query = query.where(CurriculumQuestion.verification_status == verification_status)
    questions = db.scalars(query).all()
    return {
        "questions": [{
            "id": item.id,
            "source_id": item.source_id,
            "node_id": item.node_id,
            "passage_id": item.passage_id,
            "question_type": item.question_type,
            "prompt": item.prompt,
            "options": json.loads(item.options_json),
            "correct_option": item.correct_option,
            "explanation": item.explanation,
            "difficulty": item.difficulty,
            "verification_status": item.verification_status,
            "reviewer": item.reviewer,
            "review_note": item.review_note,
        } for item in questions],
        "count": len(questions),
    }


@router.post("/admin/curriculum/questions/{question_id}/verify")
async def verify_curriculum_question(
    question_id: str,
    payload: CurriculumReviewRequest,
    request: Request,
    session: AdminSession = Depends(require_admin_session),
    store: AdminStore = Depends(get_admin_store),
    db: Session = Depends(get_db),
):
    validate_csrf(request, session)
    from backend.app.curriculum.assessment import verify_question

    try:
        item = verify_question(
            db, question_id, reviewer=payload.reviewer, review_note=payload.review_note,
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from exc
    store.log_action("curriculum.question.verified")
    return {"id": item.id, "verification_status": item.verification_status, "reviewer": item.reviewer}
