from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.curriculum.publication import publication_readiness, publish_source
from backend.app.students.models import (
    Base, CurriculumCoverageSection, CurriculumIngestionIssue, CurriculumNode, CurriculumPassage, CurriculumSource,
)


def build_source(db):
    source = CurriculumSource(
        source_key="publication-test",
        issuer="CDC",
        title="Verified Test Curriculum",
        source_url="https://example.org/test.pdf",
        framework="CDC_GRADE_11_12",
        version_label="v1",
        ingestion_status="reviewed",
        verification_status="unverified",
    )
    db.add(source)
    db.flush()
    section = CurriculumCoverageSection(
        source_id=source.id, section_key="biology", title="Biology",
        required=True, manifest_verified=True, reviewer="reviewer",
    )
    db.add(section)
    db.flush()
    node_types = ["subject", "unit", "chapter", "topic", "subtopic", "vocabulary", "learning_outcome"]
    for index, node_type in enumerate(node_types):
        node = CurriculumNode(
            source_id=source.id,
            node_code=f"BIO-{node_type.upper()}",
            node_type=node_type,
            title=node_type.title(),
            grade_level=11,
            subject_code="BIO",
            section_key="biology",
            page_start=1,
            page_end=1,
            verification_status="verified",
            reviewer="reviewer",
        )
        db.add(node)
        db.flush()
        if node_type in {"topic", "subtopic", "learning_outcome"}:
            db.add(CurriculumPassage(
                source_id=source.id,
                node_id=node.id,
                page_start=1,
                page_end=1,
                section_label="Biology",
                language="en",
                content_text=f"Reviewed {node_type} text.",
                content_sha256=f"hash-{index}",
                verification_status="verified",
                reviewer="reviewer",
            ))
    db.flush()
    return source


def test_publication_gate_requires_manifest_hierarchy_and_page_citations():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = build_source(db)
        report = publication_readiness(db, source.id)
        assert report["publishable"] is True
        published = publish_source(db, source_id=source.id, reviewer="curriculum-reviewer")
        assert published["published"] is True
        assert source.verification_status == "verified"
        assert source.ingestion_status == "complete"
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_publication_is_blocked_when_manifest_is_not_verified():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = build_source(db)
        section = db.query(CurriculumCoverageSection).filter_by(source_id=source.id).one()
        section.manifest_verified = False
        report = publication_readiness(db, source.id)
        assert report["publishable"] is False
        assert "coverage_manifest_not_verified" in report["issues"]
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_publication_is_blocked_for_unreviewed_nodes_or_missing_page_passages():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = build_source(db)
        topic = db.query(CurriculumNode).filter_by(source_id=source.id, node_type="topic").one()
        topic.verification_status = "unreviewed"
        topic.page_start = None
        report = publication_readiness(db, source.id)
        assert report["publishable"] is False
        assert "nodes_not_verified" in report["issues"]
        assert "topic_nodes_missing_page_citations" in report["issues"]
    Base.metadata.drop_all(engine)
    engine.dispose()



def test_publication_is_blocked_until_scanned_page_ocr_issue_is_resolved():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = build_source(db)
        db.add(CurriculumIngestionIssue(
            source_id=source.id,
            issue_type="ocr_required",
            page_number=7,
            detail="Scanned page requires OCR.",
            resolved=False,
        ))
        report = publication_readiness(db, source.id)
        assert report["publishable"] is False
        assert "unresolved_document_extraction_issues" in report["issues"]
        assert report["unresolved_ingestion_issues"][0]["page_number"] == 7
    Base.metadata.drop_all(engine)
    engine.dispose()
