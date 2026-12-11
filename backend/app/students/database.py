from functools import lru_cache
from threading import Lock
from collections.abc import Generator

from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import settings
from backend.app.students.models import Base

_schema_lock = Lock()
_schema_ready = False


def _database_url() -> str:
    value = settings.database_url.get_secret_value() if settings.database_url else ""
    if not value:
        raise HTTPException(503, "Student accounts are not configured yet. Connect the persistent PostgreSQL database.")
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value[len("postgres://"):]
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value[len("postgresql://"):]
    return value


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    url = _database_url()
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False}, pool_pre_ping=True)
    return create_engine(url, pool_pre_ping=True, pool_size=1, max_overflow=0, pool_recycle=300, connect_args={"connect_timeout": 8})



def upgrade_existing_schema(engine: Engine) -> None:
    """Apply additive schema upgrades for databases created by older releases."""
    additions = {
        "student_devices": {
            "hostname": "VARCHAR(63) NOT NULL DEFAULT ''",
            "uptime_seconds": "INTEGER",
            "hardware_status_json": "TEXT NOT NULL DEFAULT '{}'",
        },
        "student_goals": {
            "plan_text": "TEXT NOT NULL DEFAULT ''",
            "plan_updated_at": "TIMESTAMP WITH TIME ZONE",
        },
        "curriculum_nodes": {
            "section_key": "VARCHAR(120) NOT NULL DEFAULT ''",
            "review_note": "TEXT NOT NULL DEFAULT ''",
        },
        "curriculum_passages": {
            "review_note": "TEXT NOT NULL DEFAULT ''",
        },
        "curriculum_terms": {
            "review_note": "TEXT NOT NULL DEFAULT ''",
        },
    }
    with engine.begin() as connection:
        # Reuse this connection: the Postgres pool allows only one, so a second checkout deadlocks.
        inspector = inspect(connection)
        for table, columns in additions.items():
            if not inspector.has_table(table):
                continue
            existing = {column["name"] for column in inspector.get_columns(table)}
            for column, definition in columns.items():
                if column not in existing:
                    connection.execute(text(
                        f'ALTER TABLE "{table}" ADD COLUMN "{column}" {definition}'
                    ))
                    existing.add(column)


def ensure_schema(engine: Engine) -> None:
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if not _schema_ready:
            Base.metadata.create_all(engine)
            upgrade_existing_schema(engine)
            _schema_ready = True


def get_db() -> Generator[Session, None, None]:
    engine = get_engine()
    ensure_schema(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = factory()
    try:
        yield db
    finally:
        db.close()
