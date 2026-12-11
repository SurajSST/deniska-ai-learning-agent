import pytest
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.students.models import (
    Base, CurriculumNode, CurriculumSource,
)
from backend.app.curriculum.retrieval import (
    ingest_passage, ingest_term, search_verified_curriculum,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def make_source(db, *, verified=True):
    source = CurriculumSource(
        source_key=f"cdc-test-{uuid.uuid4()}",
        issuer="Curriculum Development Centre, Nepal",
        title="Test Curriculum",
        source_url="https://example.org/curriculum.pdf",
        framework="CDC_GRADE_11_12",
        version_label="test-v1",
        ingestion_status="complete" if verified else "identified",
        verification_status="verified" if verified else "unverified",
    )
    db.add(source)
    db.flush()
    node = CurriculumNode(
        source_id=source.id,
        node_code="BIO-CELL",
        node_type="topic",
        title="Cell structure",
        grade_level=11,
        subject_code="BIO",
        verification_status="verified",
    )
    db.add(node)
    db.flush()
    return source, node


def test_ingestion_is_idempotent_and_defaults_to_unreviewed(db):
    source, node = make_source(db)
    first, created = ingest_passage(
        db, source_id=source.id, page_start=12, page_end=12,
        content_text="A cell is the basic unit of life.", node_id=node.id,
    )
    second, created_again = ingest_passage(
        db, source_id=source.id, page_start=12, page_end=12,
        content_text="A cell is the basic unit of life.", node_id=node.id,
    )
    assert created is True
    assert created_again is False
    assert first.id == second.id
    assert first.verification_status == "unreviewed"


def test_ingestion_rejects_cross_source_node_mapping(db):
    source, _ = make_source(db)
    other_source, other_node = make_source(db)
    with pytest.raises(ValueError, match="same source"):
        ingest_passage(
            db, source_id=source.id, page_start=1, page_end=1,
            content_text="Text", node_id=other_node.id,
        )


def test_search_only_returns_fully_verified_vocabulary_and_passages(db):
    source, node = make_source(db)
    passage, _ = ingest_passage(
        db, source_id=source.id, page_start=8, page_end=8,
        section_label="Cell theory", content_text="The cell is the basic unit of life.",
        node_id=node.id,
    )
    term, _ = ingest_term(
        db, source_id=source.id, term="Cell", definition="The basic structural and functional unit of life.",
        language="en", equivalents=["कोशिका"], passage_id=passage.id, node_id=node.id,
    )
    # Imported content is intentionally invisible until human review.
    assert search_verified_curriculum(db, query="cell")["results"] == []

    passage.verification_status = "verified"
    term.verification_status = "verified"
    db.flush()
    result = search_verified_curriculum(db, query="CELL", grade_level=11, subject_code="BIO")
    assert result["status"] == "verified_results"
    assert result["results"][0]["kind"] == "vocabulary"
    assert result["results"][0]["equivalents"] == ["कोशिका"]
    assert result["results"][0]["citation"]["page_start"] == 8
    assert any(item["kind"] == "source_passage" for item in result["results"])
    question = search_verified_curriculum(db, query="What is the meaning of CELL?")
    assert question["status"] == "verified_results"
    assert question["results"][0]["term"] == "Cell"
    assert any(item["kind"] == "source_passage" for item in question["results"])


def test_unverified_source_never_appears_even_if_passage_is_reviewed(db):
    source, node = make_source(db, verified=False)
    passage, _ = ingest_passage(
        db, source_id=source.id, page_start=1, page_end=1,
        content_text="Unverified curriculum text", node_id=node.id,
    )
    passage.verification_status = "verified"
    db.flush()
    assert search_verified_curriculum(db, query="curriculum")["results"] == []


def test_search_rejects_short_queries(db):
    with pytest.raises(ValueError, match="at least two"):
        search_verified_curriculum(db, query="x")


def test_identical_text_on_different_pages_keeps_distinct_citations(db):
    source, _ = make_source(db)
    first, created_first = ingest_passage(
        db, source_id=source.id, page_start=3, page_end=3,
        content_text="Repeated header text.",
    )
    second, created_second = ingest_passage(
        db, source_id=source.id, page_start=4, page_end=4,
        content_text="Repeated header text.",
    )
    assert created_first is True
    assert created_second is True
    assert first.id != second.id
    assert first.content_sha256 != second.content_sha256


def test_selected_lesson_context_requires_verified_source_node_and_page_passage(db):
    from backend.app.curriculum.retrieval import get_verified_lesson_context
    from backend.app.students.models import CurriculumPassage

    source, node = make_source(db)
    assert get_verified_lesson_context(db, node_id=node.id) is None

    passage = CurriculumPassage(
        source_id=source.id, node_id=node.id, page_start=14, page_end=15,
        section_label="Cell structure", language="en",
        content_text="Cells contain specialised structures called organelles.",
        content_sha256="lesson-context-page-14-15",
        verification_status="verified",
    )
    db.add(passage)
    db.flush()
    result = get_verified_lesson_context(db, node_id=node.id)
    assert result["status"] == "verified_lesson"
    assert result["lesson"]["title"] == "Cell structure"
    assert result["passages"][0]["page_start"] == 14
    assert result["source"]["version"] == "test-v1"

    node.verification_status = "unreviewed"
    db.flush()
    assert get_verified_lesson_context(db, node_id=node.id) is None


def test_selected_lesson_context_rejects_passage_from_another_node(db):
    from backend.app.curriculum.retrieval import get_verified_lesson_context
    from backend.app.students.models import CurriculumPassage

    source, node = make_source(db)
    other_node = CurriculumNode(
        source_id=source.id, node_code="BIO-GEN", node_type="topic",
        title="Genetics", grade_level=11, subject_code="BIO",
        verification_status="verified",
    )
    db.add(other_node)
    db.flush()
    db.add(CurriculumPassage(
        source_id=source.id, node_id=other_node.id, page_start=20, page_end=20,
        section_label="Genetics", language="en", content_text="Genes carry information.",
        content_sha256="genetics-page-20", verification_status="verified",
    ))
    db.flush()
    assert get_verified_lesson_context(db, node_id=node.id) is None


def test_search_filters_grade_and_subject_in_sql_and_escapes_wildcards(db):
    from backend.app.students.models import CurriculumPassage

    source, node11 = make_source(db)
    node12 = CurriculumNode(
        source_id=source.id, node_code="PHY-12", node_type="topic",
        title="Optics", grade_level=12, subject_code="PHY",
        verification_status="verified",
    )
    db.add(node12)
    db.flush()
    p1 = CurriculumPassage(
        source_id=source.id, node_id=node11.id, page_start=1, page_end=1,
        section_label="S1", language="en", content_text="Wave optics and cell mechanics.",
        content_sha256="p1-hash", verification_status="verified",
    )
    p2 = CurriculumPassage(
        source_id=source.id, node_id=node12.id, page_start=2, page_end=2,
        section_label="S2", language="en", content_text="Wave interference in thin films.",
        content_sha256="p2-hash", verification_status="verified",
    )
    db.add_all([p1, p2])
    db.flush()

    filtered = search_verified_curriculum(db, query="wave", grade_level=12, subject_code="PHY", limit=1)
    assert filtered["status"] == "verified_results"
    assert len(filtered["results"]) == 1
    assert filtered["results"][0]["subject_code"] == "PHY"

    wildcard = search_verified_curriculum(db, query="____")
    assert wildcard["status"] == "no_verified_match"
