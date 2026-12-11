import hashlib

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.students.models import Base, CurriculumSource
from scripts.import_curriculum_pages import import_page_records


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def source_record(db):
    source = CurriculumSource(
        source_key="cdc-test-biology", issuer="CDC", title="Biology Grade 11",
        source_url="https://lib.moecdc.gov.np/biology.pdf",
        framework="CDC_GRADE_11_12", version_label="2082",
        document_sha256=hashlib.sha256(b"pdf bytes").hexdigest(),
        ingestion_status="identified", verification_status="unverified",
    )
    db.add(source)
    db.flush()
    return source


def page(source, number=1, text="Extracted text"):
    return {
        "source_key": source.source_key, "version": source.version_label,
        "official_source_url": source.source_url,
        "document_sha256": source.document_sha256,
        "page_start": number, "page_end": number, "language": "ne",
        "section_label": "Unit 1", "content_text": text,
    }


def test_import_creates_unreviewed_passages_without_publishing_source(db):
    source = source_record(db)
    result = import_page_records(db, source_id=source.id, records=[page(source, 1), page(source, 2)], expected_page_count=2)
    assert result["passages_created"] == 2
    assert result["verification_status"] == "unreviewed"
    assert result["source_status_changed"] is False
    assert source.verification_status == "unverified"
    assert source.ingestion_status == "identified"


def test_import_is_idempotent_and_reports_blank_pages(db):
    source = source_record(db)
    records = [page(source, 1), page(source, 2, "")]
    first = import_page_records(db, source_id=source.id, records=records, expected_page_count=2)
    second = import_page_records(db, source_id=source.id, records=records, expected_page_count=2)
    assert first["passages_created"] == 1
    assert first["pages_needing_ocr_or_blank_review"] == [2]
    assert second["duplicates_skipped"] == 1


def test_import_rejects_mismatched_pdf_checksum_and_source_metadata(db):
    source = source_record(db)
    bad = page(source)
    bad["document_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="SHA-256"):
        import_page_records(db, source_id=source.id, records=[bad], expected_page_count=1)


def test_import_requires_checksum_and_one_record_per_physical_page(db):
    source = source_record(db)
    source.document_sha256 = None
    with pytest.raises(ValueError, match="SHA-256"):
        import_page_records(db, source_id=source.id, records=[page(source)], expected_page_count=1)



def test_import_rejects_missing_physical_pdf_page(db):
    source = source_record(db)
    with pytest.raises(ValueError, match="expected PDF page count"):
        import_page_records(db, source_id=source.id, records=[page(source, 1)], expected_page_count=2)


def test_import_rejects_noncontiguous_page_numbers(db):
    source = source_record(db)
    with pytest.raises(ValueError, match="missing one or more physical PDF pages"):
        import_page_records(db, source_id=source.id, records=[page(source, 2)], expected_page_count=1)
