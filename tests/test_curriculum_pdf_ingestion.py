import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.curriculum.pdf_ingestion import ingest_pdf_bytes
from backend.app.students.models import Base, CurriculumIngestionIssue, CurriculumPassage, CurriculumSource


class FakePage:
    def __init__(self, text):
        self.text = text

    def extract_text(self):
        return self.text


class FakeReader:
    def __init__(self, _stream, texts):
        self.pages = [FakePage(text) for text in texts]
        self.is_encrypted = False


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source = CurriculumSource(
            source_key="pdf-test", issuer="CDC", title="Test PDF",
            source_url="https://example.org/test.pdf", framework="CDC_GRADE_11_12",
            version_label="v1", language="en",
            ingestion_status="identified", verification_status="unverified",
        )
        session.add(source)
        session.flush()
        yield session, source
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_pdf_extraction_creates_page_cited_unreviewed_passages(db):
    session, source = db
    factory = lambda stream: FakeReader(stream, ["Page one curriculum text.", "", "Page three curriculum text."])
    result = ingest_pdf_bytes(
        session, source_id=source.id, pdf_bytes=b"%PDF-1.7 fake",
        reader_factory=factory,
    )
    passages = session.scalars(select(CurriculumPassage).where(CurriculumPassage.source_id == source.id)).all()
    assert result["status"] == "extracted_needs_review"
    assert result["page_count"] == 3
    assert result["pages_requiring_ocr"] == [2]
    assert result["passages_created"] == 2
    assert {item.page_start for item in passages} == {1, 3}
    assert all(item.verification_status == "unreviewed" for item in passages)
    assert source.document_sha256 == result["document_sha256"]
    assert source.ingestion_status == "extracted"
    issues = session.query(CurriculumIngestionIssue).filter_by(source_id=source.id).all()
    assert len(issues) == 1
    assert issues[0].issue_type == "ocr_required"
    assert issues[0].page_number == 2
    assert issues[0].resolved is False


def test_pdf_ingestion_is_idempotent_for_same_document(db):
    session, source = db
    factory = lambda stream: FakeReader(stream, ["Page one curriculum text."])
    first = ingest_pdf_bytes(session, source_id=source.id, pdf_bytes=b"%PDF-1.7 same", reader_factory=factory)
    session.flush()
    second = ingest_pdf_bytes(session, source_id=source.id, pdf_bytes=b"%PDF-1.7 same", reader_factory=factory)
    assert first["passages_created"] == 1
    assert second["status"] == "already_ingested"
    assert session.scalar(select(CurriculumPassage).where(CurriculumPassage.source_id == source.id)) is not None


def test_pdf_ingestion_rejects_invalid_pdf_and_different_replacement(db):
    session, source = db
    with pytest.raises(ValueError, match="valid PDF"):
        ingest_pdf_bytes(session, source_id=source.id, pdf_bytes=b"not a pdf")
    factory = lambda stream: FakeReader(stream, ["First version"])
    ingest_pdf_bytes(session, source_id=source.id, pdf_bytes=b"%PDF-1.7 first", reader_factory=factory)
    with pytest.raises(ValueError, match="different PDF"):
        ingest_pdf_bytes(session, source_id=source.id, pdf_bytes=b"%PDF-1.7 second", reader_factory=factory)


def test_pdf_ingestion_refuses_to_modify_published_source(db):
    session, source = db
    source.verification_status = "verified"
    with pytest.raises(ValueError, match="immutable"):
        ingest_pdf_bytes(session, source_id=source.id, pdf_bytes=b"%PDF-1.7 test", reader_factory=lambda stream: FakeReader(stream, ["Text"]))
