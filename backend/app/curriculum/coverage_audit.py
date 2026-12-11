"""Read-only completeness audit for a Grade 11–12 curriculum source."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.students.models import (
    CurriculumCoverageSection, CurriculumIngestionIssue, CurriculumNode,
    CurriculumPassage, CurriculumSource,
)


def audit_curriculum_source_coverage(
    db: Session, *, source_id: str, expected_page_count: int,
) -> dict[str, Any]:
    """Check page, hierarchy, manifest and issue coverage without changing publication state."""
    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source does not exist.")
    if expected_page_count < 1:
        raise ValueError("Expected PDF page count must be a positive integer.")

    passages = db.scalars(
        select(CurriculumPassage).where(CurriculumPassage.source_id == source_id)
    ).all()
    nodes = db.scalars(
        select(CurriculumNode).where(CurriculumNode.source_id == source_id)
    ).all()
    sections = db.scalars(
        select(CurriculumCoverageSection).where(CurriculumCoverageSection.source_id == source_id)
    ).all()
    issues = db.scalars(
        select(CurriculumIngestionIssue).where(
            CurriculumIngestionIssue.source_id == source_id,
            CurriculumIngestionIssue.resolved.is_(False),
        )
    ).all()

    verified_pages = {
        page
        for passage in passages
        if passage.verification_status == "verified"
        for page in range(passage.page_start, passage.page_end + 1)
        if 1 <= page <= expected_page_count
    }
    resolved_issue_pages = set(db.scalars(
        select(CurriculumIngestionIssue.page_number).where(
            CurriculumIngestionIssue.source_id == source_id,
            CurriculumIngestionIssue.resolved.is_(True),
            CurriculumIngestionIssue.reviewer.is_not(None),
            CurriculumIngestionIssue.page_number.is_not(None),
            CurriculumIngestionIssue.issue_type.in_({"blank_page", "verified_blank_page", "non_text_page_reviewed"}),
        )
    ).all())
    missing_pages = sorted(
        set(range(1, expected_page_count + 1)) - verified_pages - resolved_issue_pages
    )

    required_sections = [item for item in sections if item.required]
    section_issues = []
    for section in required_sections:
        if not section.manifest_verified or not (section.reviewer or "").strip():
            section_issues.append(f"{section.section_key}: manifest not reviewed")
        if not section.page_start or not section.page_end or section.page_start < 1 or section.page_end < section.page_start or section.page_end > expected_page_count:
            section_issues.append(f"{section.section_key}: invalid or missing page range")
        matching_nodes = [
            node for node in nodes
            if node.section_key == section.section_key
            and node.verification_status == "verified"
            and node.page_start is not None and node.page_end is not None
            and section.page_start is not None and section.page_end is not None
            and node.page_start >= section.page_start
            and node.page_end <= section.page_end
        ]
        if not matching_nodes:
            section_issues.append(f"{section.section_key}: no verified hierarchy node mapped")

    passage_issues = []
    for passage in passages:
        if passage.verification_status != "verified":
            passage_issues.append(f"{passage.id}: passage not verified")
        if passage.page_start < 1 or passage.page_end < passage.page_start or passage.page_end > expected_page_count:
            passage_issues.append(f"{passage.id}: invalid page range")

    node_issues = []
    for node in nodes:
        if node.grade_level not in {11, 12}:
            node_issues.append(f"{node.node_code}: grade must be 11 or 12")
        if node.verification_status != "verified":
            node_issues.append(f"{node.node_code}: node not verified")
        if node.node_type in {"outcome", "learning_outcome"} and not node.learning_outcome.strip():
            node_issues.append(f"{node.node_code}: learning outcome is empty")
        if node.page_start is None or node.page_end is None or node.page_start < 1 or node.page_end < node.page_start or node.page_end > expected_page_count:
            node_issues.append(f"{node.node_code}: invalid page range")
        if node.parent_id:
            parent = next((item for item in nodes if item.id == node.parent_id), None)
            if parent is None or parent.verification_status != "verified":
                node_issues.append(f"{node.node_code}: parent node missing or unverified")

    blockers = []
    if source.verification_status != "verified":
        blockers.append("Source is not verified.")
    if source.ingestion_status != "complete":
        blockers.append("Source ingestion is not complete.")
    try:
        valid_checksum = bool(source.document_sha256) and len(source.document_sha256) == 64 and int(source.document_sha256, 16) >= 0
    except (TypeError, ValueError):
        valid_checksum = False
    if not valid_checksum:
        blockers.append("Verified source SHA-256 is missing or malformed.")
    if not required_sections:
        blockers.append("No required table-of-contents sections have been registered.")
    if missing_pages:
        blockers.append(f"{len(missing_pages)} PDF page(s) have no verified passage or resolved page issue.")
    if issues:
        blockers.append(f"{len(issues)} unresolved ingestion issue(s) remain.")
    blockers.extend(section_issues)
    blockers.extend(passage_issues)
    blockers.extend(node_issues)

    return {
        "source_id": source.id,
        "source_title": source.title,
        "expected_page_count": expected_page_count,
        "verified_page_count": len(verified_pages),
        "missing_page_numbers": missing_pages,
        "required_section_count": len(required_sections),
        "reviewed_required_section_count": sum(
            1 for item in required_sections
            if item.manifest_verified and (item.reviewer or "").strip()
        ),
        "curriculum_node_count": len(nodes),
        "verified_node_count": sum(1 for item in nodes if item.verification_status == "verified"),
        "unresolved_issue_count": len(issues),
        "section_issues": section_issues,
        "passage_issues": passage_issues,
        "node_issues": node_issues,
        "blockers": blockers,
        "ready_for_publication_review": not blockers,
        "publication_state_changed": False,
    }
