from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.students.models import (
    CurriculumCoverageSection, CurriculumIngestionIssue, CurriculumNode, CurriculumPassage,
    CurriculumSource, CurriculumTerm,
)

REQUIRED_HIERARCHY_TYPES = {
    "subject", "unit", "chapter", "topic", "subtopic",
    "vocabulary", "learning_outcome",
}
CITATION_REQUIRED_NODE_TYPES = {"topic", "subtopic", "learning_outcome"}


def publication_readiness(db: Session, source_id: str) -> dict:
    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source does not exist.")
    sections = db.scalars(select(CurriculumCoverageSection).where(
        CurriculumCoverageSection.source_id == source_id,
        CurriculumCoverageSection.required.is_(True),
    )).all()
    nodes = db.scalars(select(CurriculumNode).where(CurriculumNode.source_id == source_id)).all()
    passages = db.scalars(select(CurriculumPassage).where(CurriculumPassage.source_id == source_id)).all()
    terms = db.scalars(select(CurriculumTerm).where(CurriculumTerm.source_id == source_id)).all()
    ingestion_issues = db.scalars(select(CurriculumIngestionIssue).where(
        CurriculumIngestionIssue.source_id == source_id,
        CurriculumIngestionIssue.resolved.is_(False),
    )).all()

    issues: list[str] = []
    if not sections:
        issues.append("official_table_of_contents_not_registered")
    unverified_sections = [item.section_key for item in sections if not item.manifest_verified]
    if unverified_sections:
        issues.append("coverage_manifest_not_verified")

    missing_sections = []
    for section in sections:
        if not any(node.section_key == section.section_key and node.verification_status == "verified" for node in nodes):
            missing_sections.append(section.section_key)
    if missing_sections:
        issues.append("required_sections_without_verified_nodes")

    unverified_nodes = [node.node_code for node in nodes if node.verification_status != "verified"]
    if unverified_nodes:
        issues.append("nodes_not_verified")
    node_types = {node.node_type for node in nodes if node.verification_status == "verified"}
    missing_node_types = sorted(REQUIRED_HIERARCHY_TYPES - node_types)
    if missing_node_types:
        issues.append("required_hierarchy_types_missing")

    node_ids_with_passages = {passage.node_id for passage in passages if passage.node_id and passage.verification_status == "verified"}
    missing_cited_nodes = [
        node.node_code for node in nodes
        if node.node_type in CITATION_REQUIRED_NODE_TYPES
        and (node.page_start is None or node.page_end is None or node.id not in node_ids_with_passages)
    ]
    if missing_cited_nodes:
        issues.append("topic_nodes_missing_page_citations")

    unverified_passages = [passage.id for passage in passages if passage.verification_status != "verified"]
    if unverified_passages:
        issues.append("passages_not_verified")
    unverified_terms = [term.term for term in terms if term.verification_status != "verified" or not term.passage_id]
    if unverified_terms:
        issues.append("vocabulary_terms_not_verified_or_cited")
    if not passages:
        issues.append("no_source_passages_ingested")
    if ingestion_issues:
        issues.append("unresolved_document_extraction_issues")

    return {
        "source_id": source.id,
        "source_key": source.source_key,
        "publishable": not issues,
        "status": "ready_for_publication" if not issues else "blocked",
        "issues": issues,
        "required_sections": len(sections),
        "verified_sections": sum(1 for item in sections if item.manifest_verified),
        "missing_sections": missing_sections,
        "unverified_sections": unverified_sections,
        "node_count": len(nodes),
        "unverified_nodes": unverified_nodes,
        "missing_node_types": missing_node_types,
        "passage_count": len(passages),
        "unverified_passage_ids": unverified_passages,
        "uncited_topic_nodes": missing_cited_nodes,
        "term_count": len(terms),
        "unverified_or_uncited_terms": unverified_terms,
        "unresolved_ingestion_issues": [{"id": item.id, "type": item.issue_type, "page_number": item.page_number, "detail": item.detail} for item in ingestion_issues],
    }


def review_record(record, *, reviewer: str, review_note: str = "") -> None:
    record.verification_status = "verified"
    record.reviewer = reviewer.strip()[:160]
    if hasattr(record, "review_note"):
        record.review_note = review_note.strip()[:2000]
    record.reviewed_at = datetime.now(timezone.utc)


def verify_coverage_section(section: CurriculumCoverageSection, *, reviewer: str, review_note: str = "") -> None:
    section.manifest_verified = True
    section.reviewer = reviewer.strip()[:160]
    section.review_note = review_note.strip()[:2000]
    section.reviewed_at = datetime.now(timezone.utc)


def publish_source(db: Session, *, source_id: str, reviewer: str, review_note: str = "") -> dict:
    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source does not exist.")
    readiness = publication_readiness(db, source_id)
    if not readiness["publishable"]:
        return readiness
    source.ingestion_status = "complete"
    source.verification_status = "verified"
    source.reviewer = reviewer.strip()[:160]
    source.review_note = review_note.strip()[:2000]
    db.commit()
    readiness["published"] = True
    readiness["status"] = "published"
    return readiness
