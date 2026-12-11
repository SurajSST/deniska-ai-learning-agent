import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.api.routes.curriculum import curriculum_catalog, curriculum_node_detail, subjects
from backend.app.students.models import (
    Base, CurriculumNode, CurriculumPassage, CurriculumSource, StudentAccount,
)


def make_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return engine


def add_source(db, *, published=True):
    source = CurriculumSource(
        source_key=f"cdc-api-test-{uuid.uuid4()}",
        issuer="Curriculum Development Centre, Nepal",
        title="Grade 11 Biology curriculum",
        source_url="https://example.org/cdc-biology.pdf",
        framework="CDC_GRADE_11_12",
        version_label="test-2082",
        ingestion_status="complete" if published else "identified",
        verification_status="verified" if published else "unverified",
    )
    db.add(source)
    db.flush()
    return source


def add_student(db):
    student = StudentAccount(
        email=f"{uuid.uuid4()}@example.org",
        password_hash="test-hash",
        display_name="Test learner",
        grade="Grade 11",
    )
    db.add(student)
    db.flush()
    return student


def test_subjects_only_exposes_published_verified_cdc_subjects():
    engine = make_db()
    with Session(engine) as db:
        source = add_source(db)
        add_source(db, published=False)
        out_of_scope_source = add_source(db)
        db.add(CurriculumNode(
            source_id=out_of_scope_source.id, node_code="SOC", node_type="subject",
            title="Social Studies", grade_level=11, subject_code="SOC",
            verification_status="verified",
        ))
        db.add(CurriculumNode(
            source_id=source.id, node_code="BIO", node_type="subject",
            title="Biology", grade_level=11, subject_code="BIO",
            verification_status="verified",
        ))
        db.flush()
        result = subjects(db)
        assert result["status"] == "published"
        assert result["subject_count"] == 1
        assert result["subjects"][0]["title"] == "Biology"
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_catalog_and_lesson_detail_return_only_verified_source_material():
    engine = make_db()
    with Session(engine) as db:
        source = add_source(db)
        student = add_student(db)
        subject = CurriculumNode(
            source_id=source.id, node_code="BIO", node_type="subject",
            title="Biology", grade_level=11, subject_code="BIO",
            verification_status="verified",
        )
        db.add(subject)
        db.flush()
        topic = CurriculumNode(
            source_id=source.id, parent_id=subject.id, node_code="BIO-CELL",
            node_type="topic", title="Cell structure", grade_level=11,
            subject_code="BIO", page_start=12, page_end=12,
            learning_outcome="Explain cell structure.",
            extracted_text="A reviewed explanation of cell structure.",
            verification_status="verified",
        )
        db.add(topic)
        db.flush()
        db.add(CurriculumPassage(
            source_id=source.id, node_id=topic.id, page_start=12, page_end=12,
            section_label="Cell structure", language="en",
            content_text="The cell is the basic unit of life.",
            content_sha256="verified-cell-page-12",
            verification_status="verified",
        ))
        db.flush()

        catalog = curriculum_catalog(
            grade_level=11, subject_code="BIO", stream=None, limit=500,
            student=student, db=db,
        )
        assert catalog["count"] == 2
        lesson = curriculum_node_detail(node_id=topic.id, student=student, db=db)
        assert lesson["title"] == "Cell structure"
        assert lesson["passages"][0]["page_start"] == 12
        assert lesson["verification_status"] == "verified"
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_catalog_does_not_publish_unreviewed_nodes():
    engine = make_db()
    with Session(engine) as db:
        source = add_source(db)
        student = add_student(db)
        db.add(CurriculumNode(
            source_id=source.id, node_code="BIO-DRAFT", node_type="subject",
            title="Draft Biology", grade_level=11, subject_code="BIO",
            verification_status="unreviewed",
        ))
        db.flush()
        result = curriculum_catalog(
            grade_level=11, subject_code=None, stream=None, limit=500,
            student=student, db=db,
        )
        assert result["count"] == 0
        assert result["status"] == "curriculum_not_yet_published"
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_catalog_excludes_published_non_science_subjects():
    engine = make_db()
    with Session(engine) as db:
        source = add_source(db)
        student = add_student(db)
        db.add(CurriculumNode(
            source_id=source.id, node_code="SOC", node_type="subject",
            title="Social Studies", grade_level=11, subject_code="SOC",
            verification_status="verified",
        ))
        db.flush()
        result = curriculum_catalog(
            grade_level=11, subject_code=None, stream=None, limit=500,
            student=student, db=db,
        )
        assert result["count"] == 0
        assert result["status"] == "curriculum_not_yet_published"
    Base.metadata.drop_all(engine)
    engine.dispose()
