from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.students.database import get_db
from backend.app.students.models import CurriculumNode, CurriculumPassage, CurriculumSource, StudentAccount
from backend.app.students.security import get_current_student

router = APIRouter(tags=["curriculum"])

SCIENCE_SUBJECT_TITLES = {"physics", "chemistry", "biology", "mathematics", "computer science", "compulsory english", "english", "compulsory nepali", "nepali"}


def _verified_curriculum_query(db: Session, *, grade_level: int | None = None):
    statement = (
        select(CurriculumNode, CurriculumSource)
        .join(CurriculumSource, CurriculumSource.id == CurriculumNode.source_id)
        .where(
            CurriculumSource.framework == "CDC_GRADE_11_12",
            CurriculumSource.ingestion_status == "complete",
            CurriculumSource.verification_status == "verified",
            CurriculumNode.verification_status == "verified",
        )
    )
    if grade_level is not None:
        statement = statement.where(CurriculumNode.grade_level == grade_level)
    return db.execute(statement.order_by(
        CurriculumNode.grade_level,
        CurriculumNode.stream,
        CurriculumNode.subject_code,
        CurriculumNode.node_type,
        CurriculumNode.node_code,
    ))


@router.get("/curriculum/subjects")
def subjects(db: Session = Depends(get_db)):
    """Return only CDC subjects backed by a fully reviewed and published source."""
    rows = _verified_curriculum_query(db).all()
    subjects_by_key: dict[tuple, dict] = {}
    for node, source in rows:
        if node.node_type != "subject":
            continue
        if (node.title or "").strip().casefold() not in SCIENCE_SUBJECT_TITLES:
            continue
        key = (source.id, node.id)
        subjects_by_key[key] = {
            "id": node.id,
            "title": node.title,
            "subject_code": node.subject_code,
            "grade_level": node.grade_level,
            "stream": node.stream,
            "source": {
                "issuer": source.issuer,
                "title": source.title,
                "version": source.version_label,
                "url": source.source_url,
            },
            "verification_status": "verified",
        }
    result = list(subjects_by_key.values())
    return {
        "status": "published" if result else "catalog_pending_verification",
        "complete_catalog_ready": False,
        "grade_levels": [11, 12],
        "subjects": result,
        "subject_count": len(result),
        "coverage": "verified_published_subjects_only",
        "note": (
            "Only subjects from CDC sources that have passed the complete ingestion, "
            "coverage-manifest and reviewer publication checks are shown. An empty list "
            "means no complete source has been published yet; it does not mean the CDC "
            "curriculum has no subjects."
        ),
    }


@router.get("/curriculum/catalog")
def curriculum_catalog(
    grade_level: int | None = Query(default=None, ge=11, le=12),
    subject_code: str | None = Query(default=None, min_length=1, max_length=80),
    stream: str | None = Query(default=None, min_length=1, max_length=100),
    limit: int = Query(default=500, ge=1, le=1000),
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Browse the published, verified Grade 11–12 CDC hierarchy for the learner."""
    rows = _verified_curriculum_query(db, grade_level=grade_level).all()
    allowed_subject_codes = {(node.subject_code or "").casefold() for node, _source in rows if node.node_type == "subject" and (node.title or "").strip().casefold() in SCIENCE_SUBJECT_TITLES and node.subject_code}
    nodes = []
    for node, source in rows:
        if (node.subject_code or "").casefold() not in allowed_subject_codes:
            continue
        if subject_code and (node.subject_code or "").casefold() != subject_code.casefold():
            continue
        if stream and node.stream.casefold() != stream.casefold():
            continue
        nodes.append({
            "id": node.id,
            "parent_id": node.parent_id,
            "node_code": node.node_code,
            "node_type": node.node_type,
            "title": node.title,
            "grade_level": node.grade_level,
            "stream": node.stream,
            "subject_code": node.subject_code,
            "section_key": node.section_key,
            "page_start": node.page_start,
            "page_end": node.page_end,
            "learning_outcome": node.learning_outcome,
            "source": {
                "id": source.id,
                "issuer": source.issuer,
                "title": source.title,
                "version": source.version_label,
                "url": source.source_url,
            },
            "verification_status": "verified",
        })
        if len(nodes) >= limit:
            break
    return {
        "grade_level": grade_level,
        "subject_code": subject_code,
        "stream": stream,
        "nodes": nodes,
        "count": len(nodes),
        "truncated": len(nodes) >= limit,
        "status": "published" if nodes else "curriculum_not_yet_published",
        "note": "Unreviewed or incomplete curriculum material is never returned as official study content.",
    }


@router.get("/curriculum/nodes/{node_id}")
def curriculum_node_detail(
    node_id: str,
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Return a published lesson and its verified, page-cited source passages."""
    row = db.execute(
        select(CurriculumNode, CurriculumSource)
        .join(CurriculumSource, CurriculumSource.id == CurriculumNode.source_id)
        .where(
            CurriculumNode.id == node_id,
            CurriculumNode.verification_status == "verified",
            CurriculumSource.framework == "CDC_GRADE_11_12",
            CurriculumSource.ingestion_status == "complete",
            CurriculumSource.verification_status == "verified",
        )
    ).first()
    if row is None:
        raise HTTPException(404, "This curriculum lesson is not published or verified.")
    node, source = row
    subject_node = db.scalar(select(CurriculumNode).where(CurriculumNode.source_id == source.id, CurriculumNode.node_type == "subject", CurriculumNode.subject_code == node.subject_code, CurriculumNode.verification_status == "verified"))
    if subject_node is None or (subject_node.title or "").strip().casefold() not in SCIENCE_SUBJECT_TITLES:
        raise HTTPException(404, "This lesson is outside the published +2 Science catalogue.")
    passages = db.scalars(
        select(CurriculumPassage)
        .where(
            CurriculumPassage.node_id == node.id,
            CurriculumPassage.source_id == source.id,
            CurriculumPassage.verification_status == "verified",
        )
        .order_by(CurriculumPassage.page_start, CurriculumPassage.page_end)
    ).all()
    return {
        "id": node.id,
        "parent_id": node.parent_id,
        "node_code": node.node_code,
        "node_type": node.node_type,
        "title": node.title,
        "grade_level": node.grade_level,
        "stream": node.stream,
        "subject_code": node.subject_code,
        "learning_outcome": node.learning_outcome,
        "explanation": node.extracted_text,
        "source": {
            "issuer": source.issuer,
            "title": source.title,
            "version": source.version_label,
            "url": source.source_url,
        },
        "passages": [{
            "page_start": item.page_start,
            "page_end": item.page_end,
            "section": item.section_label,
            "language": item.language,
            "text": item.content_text,
        } for item in passages],
        "verification_status": "verified",
    }


@router.get("/curriculum/source-register")
async def curriculum_source_register():
    from backend.app.curriculum.source_register import source_register_status

    return source_register_status()


@router.get("/curriculum/search")
def search_curriculum(
    query: str = Query(min_length=2, max_length=120),
    grade_level: int | None = Query(default=None, ge=11, le=12),
    subject_code: str | None = Query(default=None, min_length=1, max_length=80),
    limit: int = Query(default=10, ge=1, le=20),
    student: StudentAccount = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Search only published, verified curriculum passages and glossary terms."""
    from backend.app.curriculum.retrieval import search_verified_curriculum

    try:
        allowed_codes = {
            (item["subject_code"] or "").casefold()
            for item in subjects(db)["subjects"]
            if item.get("subject_code")
        }
        if not allowed_codes or (subject_code and subject_code.casefold() not in allowed_codes):
            return {
                "query": query,
                "status": "no_verified_match",
                "results": [],
                "note": (
                    "Results are restricted to reviewed, verified curriculum sources. "
                    "No result means the system cannot yet verify this term against the selected catalogue."
                ),
            }
        result = search_verified_curriculum(
            db,
            query=query,
            grade_level=grade_level,
            subject_code=subject_code,
            limit=20 if subject_code is None else limit,
        )
        result["results"] = [
            item for item in result["results"]
            if (item.get("subject_code") or "").casefold() in allowed_codes
        ][:limit]
        if not result["results"]:
            result["status"] = "no_verified_match"
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
