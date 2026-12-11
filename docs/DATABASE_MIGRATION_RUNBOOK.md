# Database migration and recovery runbook

## Scope and hard safety rules

This runbook applies only to the Deniska AI Learning Companion repository and its future free-tier database. It does not authorize access to, inspection of, or changes to any other server or VPS.

- Work on the `development` branch only. Do not merge to `main` without owner approval.
- Never run a migration against an unknown or production database during development.
- Never drop, truncate, recreate, or overwrite an existing table to make a migration pass.
- Never delete the original SQLite files after import until the owner approves a verified backup and restore.
- Do not provision a paid database, add a payment method, or enable a paid fallback.
- Do not copy database credentials, tokens, or student records into GitHub logs or artifacts.

## Current persistence inventory

### Shared SQLAlchemy metadata

The current `backend/app/students/models.py` metadata contains these 17 tables:

1. `student_accounts`
2. `student_sessions`
3. `student_daily_usage`
4. `student_login_attempts`
5. `student_goals`
6. `student_learning_records`
7. `curriculum_sources`
8. `curriculum_nodes`
9. `student_study_preferences`
10. `curriculum_passages`
11. `curriculum_terms`
12. `curriculum_coverage_sections`
13. `curriculum_ingestion_issues`
14. `curriculum_questions`
15. `student_assessment_attempts`
16. `student_assessment_answers`
17. `student_topic_mastery`

This 17-table list is the current student/curriculum metadata inventory.

### Separate local SQLite stores

- `data/admin.sqlite3`: `admin_settings`, `admin_sessions`, `admin_audit`.
- `data/devices.sqlite3`: `device_status`.

These stores are not yet part of the shared SQLAlchemy metadata. They must be modelled and migrated as a separate reviewed schema change before a unified PostgreSQL migration is considered complete.

## Required sequence before any production migration

### 1. Establish the target and inspect only with owner authorization

- Confirm which free PostgreSQL project is the intended target. Do not create a duplicate project.
- Confirm the exact database environment and whether it contains data.
- Obtain a schema-only inventory and table row counts using read-only credentials where possible.
- Record the database engine/version, current schema, indexes, constraints, extensions, and Alembic version.
- Do not place connection strings or query results containing personal data in repository files, CI logs, or issue comments.

### 2. Freeze and back up each source

For each existing SQLite file and the student database:

- Stop application writes during the backup window.
- Create a timestamped, owner-controlled backup outside the repository.
- For SQLite, use SQLite's online backup mechanism or a consistent filesystem copy while writes are stopped.
- For PostgreSQL, create a schema-and-data dump using a trusted local client.
- Record file size, SHA-256, database identity, backup timestamp, and row counts in a private owner-held record.
- Test restoring the backup into a separate disposable database before migration.

A backup is not verified until a restore has succeeded and the restored table counts match the recorded source counts.

### 3. Build and review immutable Alembic revisions

- Generate a revision from the audited model/schema state, not from assumptions.
- Review every operation, including foreign-key ordering, indexes, unique constraints, server defaults, nullable changes, and PostgreSQL-specific behavior.
- Keep historical revisions self-contained. Do not import the live `Base.metadata` inside an old revision as a substitute for frozen DDL.
- Add a clean-database test that creates a temporary SQLite database, runs `alembic upgrade head`, and verifies all expected tables, indexes, and constraints.
- Add a PostgreSQL-compatible CI integration test only when a disposable free test database is explicitly configured; never point CI at the owner's live database.

### 4. Handle an existing database without recreating it

An existing database must not receive the initial migration blindly.

- Compare its schema against the reviewed baseline.
- If it exactly matches the baseline, use a reviewed, documented Alembic baselining procedure only after a fresh backup and explicit owner approval.
- If it differs, write a forward-only reconciliation migration that preserves all rows.
- Never use `stamp head` merely to silence an error.
- Never use `drop_all`, table recreation, or destructive autogenerate output.

### 5. Import the SQLite stores

- Convert each SQLite store into reviewed PostgreSQL tables and explicit import mappings.
- Preserve admin settings JSON, session expiry/CSRF data, audit timestamps, device IDs, firmware versions, RSSI, request IDs, and last-seen timestamps.
- Treat existing sessions as security-sensitive; decide whether to invalidate them at cutover rather than copying active sessions by default.
- Import into staging tables or a disposable target first.
- Reconcile source and target row counts and key uniqueness; compare canonicalized row hashes where appropriate.
- Verify foreign keys and application read/write behavior before cutover.
- Keep the source SQLite files untouched and read-only until the owner approves retirement.

### 6. Cutover and rollback

- Schedule a write freeze and take a final fresh backup.
- Apply the reviewed migration to the target, then import and reconcile.
- Switch the application only after health checks, authentication, learning progress, curriculum reads, admin settings, and device heartbeat checks pass.
- If any check fails, switch the application back to the previous data source and restore the verified backup. Do not attempt an improvised reverse migration.
- Keep the old data source intact until the new deployment has passed an agreed observation period and the owner explicitly approves retirement.

## Current implementation status

- Alembic configuration and dependency are present.
- CI validates `python -m alembic history` and runs the test suite on Python 3.12 and 3.14.
- The current CI run passed on commit `3c7a6a272b5c3b8b2399d94d6e708f9b3632d816`.
- There is not yet an initial schema revision.
- Request-time `Base.metadata.create_all()` and additive curriculum `ALTER TABLE` remain active for compatibility; they have not been removed.
- Admin/device SQLite stores have not been migrated.
- No database has been provisioned, inspected, modified, or migrated as part of this work.

## Exit criteria

The database migration phase is complete only when:

1. A reviewed immutable baseline and all required forward migrations exist.
2. Clean-database Alembic tests pass.
3. Existing-database reconciliation has been reviewed against an actual schema inventory.
4. Student, admin, and device data import has passed count and integrity checks in a disposable target.
5. Backup restore and rollback have been demonstrated.
6. Production startup refuses an unmigrated schema and no longer mutates schema during requests.
7. The owner explicitly approves the target and cutover.
