import hashlib

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.curriculum.coverage_audit import audit_curriculum_source_coverage
from backend.app.students.models import (
    Base, CurriculumCoverageSection, CurriculumIngestionIssue,
    CurriculumNode, CurriculumPassage, CurriculumSource,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def add_source(db, **overrides):
    values = dict(
        source_key="cdc-biology", issuer="CDC", title="Biology 2082",
        source_url="https://lib.moecdc.gov.np/biology.pdf",
        framework="CDC_GRADE_11_12", version_label="2082",
        document_sha256=hashlib.sha256(b"pdf").hexdigest(),
        ingestion_status="complete", verification_status="verified",
    )
    values.update(overrides)
    source = CurriculumSource(**values)
    db.add(source)
    db.flush()
    return source


def add_complete_section(db, source):
    section = CurriculumCoverageSection(
        source_id=source.id, section_key="unit-1", title="Unit 1",
        required=True, page_start=1, page_end=2, manifest_verified=True,
        reviewer="Subject reviewer",
    )
    db.add(section)
    db.flush()
    node = CurriculumNode(
        source_id=source.id, node_code="BIO-UNIT-1", node_type="unit",
        title="Unit 1", grade_level=11, subject_code="BIO",
        section_key="unit-1", page_start=1, page_end=2,
        verification_status="verified",
    )
    db.add(node)
    db.flush()
    for page in (1, 2):
        db.add(CurriculumPassage(
            source_id=source.id, node_id=node.id, page_start=page, page_end=page,
            section_label="Unit 1", language="en", content_text=f"Page {page} text",
            content_sha256=f"page-{page}-hash", verification_status="verified",
        ))
    db.flush()
    return section, node


def test_complete_source_coverage_passes_without_mutating_publication_state(db):
    source = add_source(db)
    add_complete_section(db, source)
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["ready_for_publication_review"] is True
    assert result["missing_page_numbers"] == []
    assert result["publication_state_changed"] is False
    assert source.verification_status == "verified"


def test_missing_page_blocks_publication_review(db):
    source = add_source(db)
    section, node = add_complete_section(db, source)
    passage = db.query(CurriculumPassage).filter_by(source_id=source.id, page_start=2).one()
    db.delete(passage)
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["missing_page_numbers"] == [2]
    assert result["ready_for_publication_review"] is False


def test_blank_page_can_be_accounted_for_only_by_resolved_issue(db):
    source = add_source(db)
    section = CurriculumCoverageSection(
        source_id=source.id, section_key="unit-1", title="Unit 1",
        required=True, page_start=1, page_end=2, manifest_verified=True, reviewer="Reviewer",
    )
    db.add(section)
    node = CurriculumNode(
        source_id=source.id, node_code="BIO-U1", node_type="unit", title="Unit 1",
        grade_level=11, subject_code="BIO", section_key="unit-1",
        page_start=1, page_end=2, verification_status="verified",
    )
    db.add(node)
    db.flush()
    db.add(CurriculumPassage(
        source_id=source.id, node_id=node.id, page_start=1, page_end=1,
        content_text="Page one", content_sha256="page-one", verification_status="verified",
    ))
    db.add(CurriculumIngestionIssue(
        source_id=source.id, issue_type="blank_page", page_number=2,
        detail="Verified blank separator page", resolved=True, reviewer="Reviewer",
    ))
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["missing_page_numbers"] == []
    assert result["ready_for_publication_review"] is True


def test_unresolved_issue_and_unreviewed_node_block_source(db):
    source = add_source(db)
    _, node = add_complete_section(db, source)
    node.verification_status = "unreviewed"
    db.add(CurriculumIngestionIssue(
        source_id=source.id, issue_type="ocr_required", page_number=1,
        detail="OCR review is pending", resolved=False,
    ))
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["unresolved_issue_count"] == 1
    assert result["node_issues"]
    assert result["ready_for_publication_review"] is False


def test_unverified_source_and_missing_manifest_block_review(db):
    source = add_source(db, verification_status="unverified")
    section, node = add_complete_section(db, source)
    section.manifest_verified = False
    section.reviewer = ""
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert any("Source is not verified" in item for item in result["blockers"])
    assert result["section_issues"]
    assert result["ready_for_publication_review"] is False


def test_unknown_source_and_invalid_page_count_raise(db):
    with pytest.raises(ValueError, match="does not exist"):
        audit_curriculum_source_coverage(db, source_id="missing", expected_page_count=1)
    source = add_source(db)
    with pytest.raises(ValueError, match="positive integer"):
        audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=0)


def test_resolved_ocr_issue_does_not_replace_a_missing_page_passage(db):
    source = add_source(db)
    add_complete_section(db, source)
    passage = db.query(CurriculumPassage).filter_by(source_id=source.id, page_start=2).one()
    db.delete(passage)
    db.add(CurriculumIngestionIssue(
        source_id=source.id, issue_type="ocr_required", page_number=2,
        detail="OCR operation was marked complete but page content was not imported.",
        resolved=True, reviewer="Reviewer",
    ))
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["missing_page_numbers"] == [2]
    assert result["ready_for_publication_review"] is False


def test_blank_page_exception_requires_reviewer(db):
    source = add_source(db)
    section = CurriculumCoverageSection(
        source_id=source.id, section_key="unit-1", title="Unit 1",
        required=True, page_start=1, page_end=2, manifest_verified=True, reviewer="Reviewer",
    )
    db.add(section)
    node = CurriculumNode(
        source_id=source.id, node_code="BIO-U1", node_type="unit", title="Unit 1",
        grade_level=11, subject_code="BIO", section_key="unit-1",
        page_start=1, page_end=2, verification_status="verified",
    )
    db.add(node)
    db.flush()
    db.add(CurriculumPassage(
        source_id=source.id, node_id=node.id, page_start=1, page_end=1,
        content_text="Page one", content_sha256="page-one", verification_status="verified",
    ))
    db.add(CurriculumIngestionIssue(
        source_id=source.id, issue_type="blank_page", page_number=2,
        detail="Blank page", resolved=True, reviewer=None,
    ))
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["missing_page_numbers"] == [2]


def test_unreviewed_passage_and_malformed_checksum_block_review(db):
    source = add_source(db, document_sha256="not-a-sha256")
    add_complete_section(db, source)
    passage = db.query(CurriculumPassage).filter_by(source_id=source.id, page_start=1).one()
    passage.verification_status = "unreviewed"
    db.flush()
    result = audit_curriculum_source_coverage(db, source_id=source.id, expected_page_count=2)
    assert result["passage_issues"]
    assert any("SHA-256" in item for item in result["blockers"])
    assert result["ready_for_publication_review"] is False
