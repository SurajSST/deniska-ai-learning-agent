from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.students.models import (
    CurriculumNode, CurriculumPassage, CurriculumSource, CurriculumTerm,
)


def normalize_term(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(value.split())


def ingest_passage(
    db: Session,
    *,
    source_id: str,
    page_start: int,
    page_end: int,
    content_text: str,
    section_label: str = "",
    language: str = "ne",
    node_id: str | None = None,
) -> tuple[CurriculumPassage, bool]:
    """Store an extracted passage as unreviewed; never make imported text searchable by default."""
    text = content_text.strip()
    if not text or len(text) > 30000:
        raise ValueError("Passage text must contain 1–30,000 characters.")
    if page_start < 1 or page_end < page_start:
        raise ValueError("Passage page range is invalid.")
    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source does not exist.")
    if node_id:
        node = db.get(CurriculumNode, node_id)
        if node is None or node.source_id != source_id:
            raise ValueError("Mapped curriculum node must belong to the same source.")
    identity = f"{page_start}:{page_end}:{section_label.strip()}:{node_id or ''}:{text}"
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    existing = db.scalar(select(CurriculumPassage).where(
        CurriculumPassage.source_id == source_id,
        CurriculumPassage.content_sha256 == digest,
    ))
    if existing:
        return existing, False
    passage = CurriculumPassage(
        source_id=source_id,
        node_id=node_id,
        page_start=page_start,
        page_end=page_end,
        section_label=section_label.strip()[:300],
        language=language[:20],
        content_text=text,
        content_sha256=digest,
        verification_status="unreviewed",
    )
    db.add(passage)
    db.flush()
    return passage, True


def ingest_term(
    db: Session,
    *,
    source_id: str,
    term: str,
    definition: str,
    language: str = "en",
    equivalents: list[str] | None = None,
    passage_id: str | None = None,
    node_id: str | None = None,
) -> tuple[CurriculumTerm, bool]:
    clean_term = " ".join(term.split())
    clean_definition = definition.strip()
    normalized = normalize_term(clean_term)
    if not normalized or len(clean_term) > 240 or not clean_definition or len(clean_definition) > 5000:
        raise ValueError("Term and definition must be non-empty and within their length limits.")
    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source does not exist.")
    if passage_id:
        passage = db.get(CurriculumPassage, passage_id)
        if passage is None or passage.source_id != source_id:
            raise ValueError("Vocabulary citation must belong to the same source.")
    if node_id:
        node = db.get(CurriculumNode, node_id)
        if node is None or node.source_id != source_id:
            raise ValueError("Mapped curriculum node must belong to the same source.")
    existing = db.scalar(select(CurriculumTerm).where(
        CurriculumTerm.source_id == source_id,
        CurriculumTerm.normalized_term == normalized,
        CurriculumTerm.language == language,
    ))
    if existing:
        return existing, False
    import json
    item = CurriculumTerm(
        source_id=source_id,
        node_id=node_id,
        passage_id=passage_id,
        term=clean_term,
        normalized_term=normalized,
        language=language[:20],
        definition=clean_definition,
        equivalents_json=json.dumps(equivalents or [], ensure_ascii=False),
        verification_status="unreviewed",
    )
    db.add(item)
    db.flush()
    return item, True


def _source_is_published(source: CurriculumSource) -> bool:
    return source.verification_status == "verified" and source.ingestion_status in {"reviewed", "complete"}


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_verified_curriculum(
    db: Session,
    *,
    query: str,
    grade_level: int | None = None,
    subject_code: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Search only teacher-reviewed vocabulary/passages from published source versions."""
    normalized = normalize_term(query)
    if len(normalized) < 2:
        raise ValueError("Search query must contain at least two characters.")
    limit = max(1, min(limit, 20))

    tokens = [normalize_term(item) for item in re.findall(r"[\w-]+", query, flags=re.UNICODE)]
    candidates = list(dict.fromkeys([normalized] + sorted((item for item in tokens if len(item) >= 2), key=len, reverse=True)))[:10]
    stopwords = {"what", "is", "the", "meaning", "of", "explain", "define", "describe", "please", "can", "you", "me", "about", "how", "why", "does", "do", "a", "an"}
    passage_tokens = [item for item in candidates[1:] if len(item) >= 3 and item not in stopwords] or [normalized]
    term_stmt = (
        select(CurriculumTerm, CurriculumSource, CurriculumNode, CurriculumPassage)
        .join(CurriculumSource, CurriculumSource.id == CurriculumTerm.source_id)
        .outerjoin(CurriculumNode, CurriculumNode.id == CurriculumTerm.node_id)
        .outerjoin(CurriculumPassage, CurriculumPassage.id == CurriculumTerm.passage_id)
        .where(
            CurriculumTerm.normalized_term.in_(candidates),
            CurriculumTerm.verification_status == "verified",
            CurriculumPassage.verification_status == "verified",
            or_(CurriculumNode.id.is_(None), CurriculumNode.verification_status == "verified"),
            CurriculumSource.verification_status == "verified",
            CurriculumSource.ingestion_status.in_({"reviewed", "complete"}),
        )
    )
    if grade_level is not None:
        term_stmt = term_stmt.where(CurriculumNode.grade_level == grade_level)
    if subject_code:
        term_stmt = term_stmt.where(func.lower(CurriculumNode.subject_code) == subject_code.casefold())
    term_rows = db.execute(term_stmt.limit(limit)).all()

    results: list[dict[str, Any]] = []
    for term, source, node, passage in sorted(term_rows, key=lambda row: candidates.index(row[0].normalized_term) if row[0].normalized_term in candidates else len(candidates)):
        if passage is None or passage.verification_status != "verified":
            continue
        if node and node.verification_status != "verified":
            continue
        if grade_level and (node is None or node.grade_level != grade_level):
            continue
        if subject_code and (node is None or node.subject_code.casefold() != subject_code.casefold()):
            continue
        results.append({
            "kind": "vocabulary",
            "term": term.term,
            "definition": term.definition,
            "language": term.language,
            "equivalents": __import__("json").loads(term.equivalents_json),
            "topic": node.title if node else None,
            "subject_code": node.subject_code if node else None,
            "grade_level": node.grade_level if node else None,
            "citation": {
                "issuer": source.issuer,
                "title": source.title,
                "version": source.version_label,
                "url": source.source_url,
                "page_start": passage.page_start if passage else None,
                "page_end": passage.page_end if passage else None,
                "section": passage.section_label if passage else "",
                "verification": "verified",
            },
        })

    # Phrase search against verified passages. Exact vocabulary entries are ranked first.
    passage_stmt = (
        select(CurriculumPassage, CurriculumSource, CurriculumNode)
        .join(CurriculumSource, CurriculumSource.id == CurriculumPassage.source_id)
        .outerjoin(CurriculumNode, CurriculumNode.id == CurriculumPassage.node_id)
        .where(
            CurriculumPassage.verification_status == "verified",
            CurriculumSource.verification_status == "verified",
            CurriculumSource.ingestion_status.in_({"reviewed", "complete"}),
            or_(*[CurriculumPassage.content_text.ilike(f"%{_escape_like(item)}%", escape="\\") for item in passage_tokens]),
            or_(CurriculumNode.id.is_(None), CurriculumNode.verification_status == "verified"),
        )
    )
    if grade_level is not None:
        passage_stmt = passage_stmt.where(CurriculumNode.grade_level == grade_level)
    if subject_code:
        passage_stmt = passage_stmt.where(func.lower(CurriculumNode.subject_code) == subject_code.casefold())
    passage_rows = db.execute(passage_stmt.limit(limit)).all()
    for passage, source, node in passage_rows:
        if node and node.verification_status != "verified":
            continue
        if grade_level and (node is None or node.grade_level != grade_level):
            continue
        if subject_code and (node is None or node.subject_code.casefold() != subject_code.casefold()):
            continue
        results.append({
            "kind": "source_passage",
            "text": passage.content_text[:5000],
            "topic": node.title if node else None,
            "subject_code": node.subject_code if node else None,
            "grade_level": node.grade_level if node else None,
            "citation": {
                "issuer": source.issuer,
                "title": source.title,
                "version": source.version_label,
                "url": source.source_url,
                "page_start": passage.page_start,
                "page_end": passage.page_end,
                "section": passage.section_label,
                "verification": "verified",
            },
        })
    return {
        "query": query,
        "status": "verified_results" if results else "no_verified_match",
        "results": results[:limit],
        "note": (
            "Results are restricted to reviewed, verified curriculum sources. "
            "No result means the system cannot yet verify this term against the selected catalogue."
        ),
    }



def get_verified_lesson_context(db: Session, *, node_id: str) -> dict[str, Any] | None:
    """Return one explicitly selected, fully published lesson with page-cited passages."""
    row = db.execute(
        select(CurriculumNode, CurriculumSource)
        .join(CurriculumSource, CurriculumSource.id == CurriculumNode.source_id)
        .where(
            CurriculumNode.id == node_id,
            CurriculumNode.verification_status == "verified",
            CurriculumSource.framework == "CDC_GRADE_11_12",
            CurriculumSource.verification_status == "verified",
            CurriculumSource.ingestion_status == "complete",
        )
    ).first()
    if row is None:
        return None
    node, source = row
    passages = db.scalars(
        select(CurriculumPassage)
        .where(
            CurriculumPassage.node_id == node.id,
            CurriculumPassage.source_id == source.id,
            CurriculumPassage.verification_status == "verified",
        )
        .order_by(CurriculumPassage.page_start, CurriculumPassage.page_end)
        .limit(12)
    ).all()
    if not passages:
        return None
    parent = db.get(CurriculumNode, node.parent_id) if node.parent_id else None
    if parent and (parent.source_id != source.id or parent.verification_status != "verified"):
        parent = None
    return {
        "status": "verified_lesson",
        "lesson": {
            "id": node.id,
            "title": node.title,
            "node_type": node.node_type,
            "grade_level": node.grade_level,
            "stream": node.stream,
            "subject_code": node.subject_code,
            "parent_title": parent.title if parent else None,
            "learning_outcome": node.learning_outcome,
            "extracted_text": node.extracted_text[:5000],
        },
        "source": {
            "issuer": source.issuer,
            "title": source.title,
            "version": source.version_label,
            "url": source.source_url,
            "sha256": source.document_sha256,
        },
        "passages": [{
            "page_start": item.page_start,
            "page_end": item.page_end,
            "section": item.section_label,
            "language": item.language,
            "text": item.content_text[:5000],
        } for item in passages],
        "note": "Use only this selected lesson and its page-cited passages for CDC curriculum claims.",
    }
