"""Structured Grade 11–12 lesson authoring with strict source-citation gates.

Draft templates are intentionally empty: this module never invents CDC chapter titles,
learning outcomes, examples, or answer keys. A package can be published only after
its source, node, passages, and every content section have passed human review.
"""
from __future__ import annotations

from typing import Any

REQUIRED_PRACTICE_LEVELS = ("easy", "medium", "challenge")
REQUIRED_CONTENT_LISTS = (
    "learning_outcomes", "key_terms", "explanations", "worked_examples",
    "misconceptions", "nepal_applications", "assessment_rubric",
)


def build_lesson_package_draft(*, node: Any, source: Any, passages: list[Any]) -> dict[str, Any]:
    """Build a blank, page-aware authoring template from an existing curriculum node."""
    citations = [{
        "passage_id": item.id,
        "page_start": item.page_start,
        "page_end": item.page_end,
        "section": item.section_label,
        "verification_status": item.verification_status,
    } for item in passages if item.source_id == source.id and item.node_id == node.id]
    return {
        "schema_version": "1.0",
        "status": "draft",
        "authorship": "original_teacher_reviewed_explanation",
        "source": {
            "source_id": source.id, "issuer": source.issuer, "title": source.title,
            "version": source.version_label, "official_url": source.source_url,
            "sha256": source.document_sha256,
            "verification_status": source.verification_status,
            "ingestion_status": source.ingestion_status,
        },
        "curriculum_node": {
            "node_id": node.id, "node_code": node.node_code, "title": node.title,
            "node_type": node.node_type, "grade_level": node.grade_level,
            "stream": node.stream, "subject_code": node.subject_code,
            "learning_outcome_from_source": node.learning_outcome,
            "verification_status": node.verification_status,
            "page_start": node.page_start, "page_end": node.page_end,
        },
        "citations": citations,
        "learning_outcomes": [], "key_terms": [], "explanations": [],
        "worked_examples": [], "guided_practice": [],
        "independent_practice": {level: [] for level in REQUIRED_PRACTICE_LEVELS},
        "answer_key": [], "misconceptions": [], "nepal_applications": [],
        "assessment_rubric": [], "recap": "", "self_check": "",
        "review": {
            "subject_reviewer": "", "review_note": "", "reviewed_at": None,
            "source_pages_checked": False, "answer_key_checked": False,
            "publication_approved": False,
        },
    }


def validate_lesson_package(package: dict[str, Any]) -> list[str]:
    """Return blocking issues; structural completeness never grants auto-approval."""
    errors: list[str] = []
    source = package.get("source") or {}
    node = package.get("curriculum_node") or {}
    citations = package.get("citations") or []
    verified_ids = {
        item.get("passage_id") for item in citations
        if item.get("passage_id") and item.get("verification_status") == "verified"
    }
    if package.get("schema_version") != "1.0":
        errors.append("Unsupported or missing lesson package schema_version.")
    if source.get("verification_status") != "verified" or source.get("ingestion_status") != "complete":
        errors.append("The source must be verified and completely ingested.")
    if node.get("verification_status") != "verified":
        errors.append("The curriculum node must be verified.")
    if not citations:
        errors.append("At least one page-addressable source citation is required.")
    if not verified_ids:
        errors.append("At least one verified source passage is required.")
    for field in REQUIRED_CONTENT_LISTS:
        if not isinstance(package.get(field), list) or not package[field]:
            errors.append(f"{field} must contain reviewed content.")
    for field in ("recap", "self_check"):
        if not isinstance(package.get(field), str) or not package[field].strip():
            errors.append(f"{field} must not be empty.")
    for level in REQUIRED_PRACTICE_LEVELS:
        items = (package.get("independent_practice") or {}).get(level)
        if not isinstance(items, list) or not items:
            errors.append(f"independent_practice.{level} must contain at least one task.")

    def check_citations(items: list[Any], label: str) -> None:
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(f"{label}[{index}] must be an object.")
                continue
            refs = item.get("citation_ids") or []
            if not refs:
                errors.append(f"{label}[{index}] needs page citations.")
            elif any(ref not in verified_ids for ref in refs):
                errors.append(f"{label}[{index}] cites a missing or unverified passage.")

    for field in (
        "learning_outcomes", "key_terms", "explanations", "worked_examples",
        "guided_practice", "answer_key", "misconceptions",
        "nepal_applications", "assessment_rubric",
    ):
        items = package.get(field) or []
        if isinstance(items, list):
            check_citations(items, field)
    practice = package.get("independent_practice") or {}
    if isinstance(practice, dict):
        for level in REQUIRED_PRACTICE_LEVELS:
            items = practice.get(level) or []
            if isinstance(items, list):
                check_citations(items, f"independent_practice.{level}")

    review = package.get("review") or {}
    if package.get("status") == "published":
        if not str(review.get("subject_reviewer") or "").strip():
            errors.append("A named subject reviewer is required for publication.")
        if not review.get("source_pages_checked") or not review.get("answer_key_checked"):
            errors.append("Source pages and answer keys must be independently checked.")
        if not review.get("publication_approved"):
            errors.append("Explicit publication approval is required.")
    elif package.get("status") not in {"draft", "review"}:
        errors.append("Package status must be draft, review or published.")
    if not node.get("node_id") or not source.get("source_id"):
        errors.append("Source and curriculum node identifiers are required.")
    return errors
