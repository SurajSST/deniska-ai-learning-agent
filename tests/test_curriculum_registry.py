from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.curriculum.registry_service import sync_discovered_sources
from backend.app.students.models import Base, CurriculumSource


def test_source_register_sync_is_idempotent_and_never_marks_sources_verified():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        first = sync_discovered_sources(db)
        second = sync_discovered_sources(db)
        sources = db.scalars(select(CurriculumSource)).all()
        assert first["created"] == first["total_registered"]
        assert second["created"] == 0
        assert second["already_present"] == first["total_registered"]
        assert all(item.ingestion_status == "identified" for item in sources)
        assert all(item.verification_status == "unverified" for item in sources)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_source_sync_does_not_overwrite_existing_reviewed_source():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(CurriculumSource(
            source_key="cdc-grade-11-12-compulsory",
            issuer="Curriculum Development Centre, Nepal",
            title="Reviewed title",
            source_url="https://example.org/reviewed.pdf",
            framework="CDC_GRADE_11_12",
            version_label="2077-updated-2082",
            ingestion_status="reviewed",
            verification_status="verified",
            reviewer="teacher@example.org",
        ))
        db.commit()
        result = sync_discovered_sources(db)
        item = db.scalar(select(CurriculumSource).where(
            CurriculumSource.source_key == "cdc-grade-11-12-compulsory"
        ))
        assert result["created"] == result["total_registered"] - 1
        assert item.title == "Reviewed title"
        assert item.verification_status == "verified"
        assert item.reviewer == "teacher@example.org"
    Base.metadata.drop_all(engine)
    engine.dispose()
