from sqlalchemy import create_engine, inspect, text

from backend.app.students.database import upgrade_existing_schema


def test_existing_curriculum_tables_receive_additive_columns():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE curriculum_nodes (id VARCHAR(36) PRIMARY KEY, title VARCHAR(200))"))
        connection.execute(text("CREATE TABLE curriculum_passages (id VARCHAR(36) PRIMARY KEY, content_text TEXT)"))
        connection.execute(text("CREATE TABLE curriculum_terms (id VARCHAR(36) PRIMARY KEY, term VARCHAR(100))"))

    upgrade_existing_schema(engine)
    columns = {
        table: {item["name"] for item in inspect(engine).get_columns(table)}
        for table in ("curriculum_nodes", "curriculum_passages", "curriculum_terms")
    }
    assert {"section_key", "review_note"}.issubset(columns["curriculum_nodes"])
    assert "review_note" in columns["curriculum_passages"]
    assert "review_note" in columns["curriculum_terms"]

    # The upgrade is idempotent.
    upgrade_existing_schema(engine)
    engine.dispose()


def test_upgrade_works_with_a_single_connection_pool(tmp_path):
    # Mirrors the production Postgres pool (pool_size=1, max_overflow=0).
    from sqlalchemy.pool import QueuePool

    engine = create_engine(
        f"sqlite:///{tmp_path / 'one.db'}",
        poolclass=QueuePool, pool_size=1, max_overflow=0, pool_timeout=1,
    )
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE curriculum_terms (id VARCHAR(36) PRIMARY KEY, term VARCHAR(100))"))

    upgrade_existing_schema(engine)
    assert "review_note" in {item["name"] for item in inspect(engine).get_columns("curriculum_terms")}
    engine.dispose()
