# Master Database — Repository Audit and ERD (Phase 0)

Audit target: `development` branch of `projectdeniska-debug/deniska-ai-learning-agent`.
Audit date: 2026-11-20.
Scope: source-code and configuration review only. No production host, cloud account, live database, or local machine was accessed.

## 1. Safety boundary

- All implementation work remains on `development`; `main` is not modified.
- No provider project or database was created or provisioned during this audit.
- No schema migration, database write, SQLite import, data deletion, deployment, billing activation, or secret rotation was performed.
- The zero-cost requirement is a hard stop: no paid plans, metered overages, trial-credit dependencies, auto-upgrades, or hidden billing. Disable/throttle a feature when its free allowance is exhausted.
- Never paste secret values into chat or commit them. Only variable names and configuration presence may be inspected.

## 2. Confirmed repository findings

### Shared learner/curriculum database

The application uses SQLAlchemy 2.x and a configured `DATABASE_URL`. The database URL is held as a Pydantic `SecretStr`, and PostgreSQL URL schemes are normalized to the psycopg SQLAlchemy driver.

The existing `backend/app/students/models.py` defines a shared declarative `Base` and, at minimum, the following tables (the model file continues beyond the excerpt inspected in this audit):

- `student_accounts`: learner identity, email, password hash, display name, grade/stream label, target, subject selection, daily study-hours preference, active flag.
- `student_sessions`: hashed session token, learner FK, CSRF token, expiry and creation timestamps.
- `student_daily_usage`: per-learner/per-day AI request and estimated-token counters, unique learner/date pair.
- `student_login_attempts`: hashed IP key and attempt window/counter.
- `student_goals`: learner-owned academic goal and target information.
- `student_learning_records`: learner/goal-linked study activity, subject/topic, duration, score/confidence and reflection.
- `student_study_preferences`: learner-owned timezone, preferred wake/sleep time, commitments, study windows and break limits.
- `curriculum_sources`: versioned source registry, issuer, framework, source URL, hashes, storage reference, ingestion/review state and supersession link.
- `curriculum_nodes`: source-linked hierarchy with parent/child relation, grade, stream, subject, section, learning outcome and review state.
- `curriculum_passages`: source/page-addressable text with content hash and verification metadata.
- `curriculum_terms`: vocabulary/definition records linked to source, node and optionally passage.
- `curriculum_coverage_sections`: audited table-of-contents/coverage manifest.
- `curriculum_ingestion_issues`: persisted extraction/OCR/review gaps.
- `curriculum_questions`, assessment-attempt/answer, and topic-mastery models are also referenced by application documentation and route imports; confirm their complete field/constraint inventory during the migration implementation review.

Important: the application currently calls `Base.metadata.create_all(engine)` and performs additive `ALTER TABLE` operations from `backend/app/students/database.py` when a request obtains a DB session. This is not an acceptable production migration strategy. Replace it with explicit, reviewed Alembic migrations and a controlled release step. Do not perform DDL from ordinary request startup.

### Separate SQLite persistence

`backend/app/core/admin_store.py` creates and uses `data/admin.sqlite3` with:

- `admin_settings`: JSON settings blob and update time.
- `admin_sessions`: hashed session token, CSRF token and expiry.
- `admin_audit`: action and timestamp only (no actor, target, request ID or structured metadata).

`backend/app/core/device_store.py` creates and uses `data/devices.sqlite3` with:

- `device_status`: device ID, firmware version, Wi-Fi RSSI, last request ID and last-seen timestamp.

These local files are not a safe authoritative store for an ephemeral or horizontally scaled deployment. Preserve them as import sources until PostgreSQL import counts and integrity checks pass. Do not delete them during the first migration.

### Device authentication

The current heartbeat endpoint validates one deployment-wide `DEVICE_API_TOKEN` using constant-time comparison. This is a prototype credential, not a fleet identity system. The master design must add a device registry and individually provisioned credentials stored only as hashes, with enrollment, owner binding, scopes, rotation, revocation and last-used metadata. Do not place AI provider keys, admin credentials or learner session credentials in ESP32 firmware.

### Environment and deployment configuration

Inspected environment examples expose names such as `DATABASE_URL`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `DEVICE_API_TOKEN`, `FRONTEND_ORIGINS`, `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, and `AI_BASE_URL`; no secret values were inspected or copied into this document.

The repository has a Python project configuration and a backend test workflow. No `render.yaml`, `vercel.json`, or `wrangler.toml` was found at the checked root paths. This does not prove there is no external deployment; it means deployment ownership/URL and host state remain unverified.

### Documentation drift to resolve

The current root README still describes the app as private-admin-only and says there is no public signup/student dashboard. The newer project-status/roadmap material describes student registration/login, learner goals, curriculum retrieval and assessment APIs as implemented. Treat the code and current tests as the source of truth; reconcile README and architecture documents after the audit so they do not mislead future deployment work.

## 3. Proposed master logical ERD

This is a target design, not a claim that all these tables already exist. Preserve current table names/IDs where practical to avoid destructive rewrites.

```mermaid
erDiagram
  STUDENT_ACCOUNT ||--o{ STUDENT_SESSION : owns
  STUDENT_ACCOUNT ||--o{ STUDENT_DAILY_USAGE : consumes
  STUDENT_ACCOUNT ||--o{ STUDENT_GOAL : sets
  STUDENT_ACCOUNT ||--o{ STUDENT_LEARNING_RECORD : records
  STUDENT_ACCOUNT ||--o| STUDENT_STUDY_PREFERENCES : configures
  STUDENT_GOAL ||--o{ STUDENT_LEARNING_RECORD : groups

  CURRICULUM_SOURCE ||--o{ CURRICULUM_NODE : defines
  CURRICULUM_NODE o|--o{ CURRICULUM_NODE : parent_of
  CURRICULUM_SOURCE ||--o{ CURRICULUM_PASSAGE : contains
  CURRICULUM_NODE o|--o{ CURRICULUM_PASSAGE : maps_to
  CURRICULUM_SOURCE ||--o{ CURRICULUM_TERM : owns
  CURRICULUM_PASSAGE o|--o{ CURRICULUM_TERM : cites
  CURRICULUM_SOURCE ||--o{ CURRICULUM_COVERAGE_SECTION : audits
  CURRICULUM_SOURCE ||--o{ CURRICULUM_INGESTION_ISSUE : tracks
  CURRICULUM_NODE ||--o{ CURRICULUM_QUESTION : maps
  CURRICULUM_QUESTION ||--o{ ASSESSMENT_ANSWER : answered_in
  STUDENT_ACCOUNT ||--o{ ASSESSMENT_ATTEMPT : takes
  ASSESSMENT_ATTEMPT ||--o{ ASSESSMENT_ANSWER : contains
  STUDENT_ACCOUNT ||--o{ TOPIC_MASTERY : develops
  CURRICULUM_NODE ||--o{ TOPIC_MASTERY : measures

  ADMIN_USER ||--o{ ADMIN_SESSION : owns
  ADMIN_USER ||--o{ AUDIT_EVENT : performs
  DEVICE ||--o{ DEVICE_CREDENTIAL : authenticates_with
  STUDENT_ACCOUNT o|--o{ DEVICE : may_own
  DEVICE ||--o{ DEVICE_HEARTBEAT : emits
  AI_PROVIDER ||--o{ AI_MODEL : offers
  AI_PROVIDER ||--o{ AI_USAGE_EVENT : records
  STUDENT_ACCOUNT o|--o{ AI_USAGE_EVENT : requests
  OBJECT_METADATA }o--|| CURRICULUM_SOURCE : may_attach_to
```

### Target domains and boundaries

1. **Identity and access** — retain current learner identity/session tables; add explicit roles, permissions and admin identities only where required by existing routes. Avoid duplicating the existing student authentication system.
2. **Science curriculum** — preserve source versioning and source-linked hierarchy. Keep the current Science-only scope. Curriculum records must retain provenance, language, version, page citation and review state.
3. **Learning and assessment** — keep learner ownership enforced at query and service layers; attempts/answers/mastery must reference the learner and relevant curriculum node/question.
4. **Devices** — registry, owner/assignment, individual credential hashes, scopes, enrollment/revocation, heartbeat history, firmware release metadata and idempotent command ledger.
5. **AI usage and routing** — provider/model catalogue, availability state, per-provider/global/learner quotas, usage ledger and redacted failures. Secret values remain in host secret configuration; DB stores secret *names/references* only.
6. **Admin and audit** — admin identity/session, versioned settings, feature flags and structured append-only audit events. Record actor, action, target type/ID, timestamp, request/correlation ID and safe metadata; never raw secrets or private prompt content.
7. **Object metadata** — file key, hash, MIME type, size, owner, source linkage, verification, retention and upload status. File bytes remain in private object storage, not PostgreSQL.
8. **Operations** — migration revision, backup manifest, restore-test record and health/quota snapshots. Do not turn PostgreSQL into a verbose log sink.

## 4. Migration sequence (safe, reversible)

1. Freeze the current schema inventory from the complete model file and all route/service queries. Add an automated metadata/table inventory test.
2. Add Alembic configuration and a baseline migration that matches the existing deployed PostgreSQL schema. Compare generated metadata with the live schema before applying anything.
3. Add PostgreSQL models/migrations for admin settings, admin sessions, structured audit events, device registry, credential hashes, heartbeat history and device command idempotency.
4. Build a one-time, repeatable SQLite import command with dry-run mode. Import settings, sessions only if still valid, audit rows and device status. Hash/validate as appropriate; never import plaintext tokens (the existing SQLite stores already hold admin session token hashes).
5. Verify source/destination row counts, uniqueness, foreign keys, timestamp conversion, settings JSON validity, device IDs and heartbeat records. Record a reconciliation report.
6. Take and verify an encrypted pre-cutover backup. Test restore into a separate temporary database before switching production reads/writes.
7. Cut over behind a configuration/feature flag, monitor errors, and keep the original SQLite files read-only for a defined rollback window. Do not dual-write indefinitely.
8. Remove SQLite runtime dependencies only after a successful rollback window and explicit verification. Archive or securely delete old files only after owner approval and a verified backup.

## 5. Required hardening before public release

- PostgreSQL TLS, least-privilege application role, pooled application connections and a separate direct migration/backup connection.
- Explicit Alembic migrations; no `create_all` or automatic `ALTER TABLE` in production request handling.
- Atomic database-backed quota updates and login throttles; no paid Redis dependency.
- Per-device credential hash, scope, revocation and rotation; HTTPS with certificate validation in firmware.
- Object-level ownership tests for every student endpoint; role checks for admin/teacher/device actors.
- Structured audit events and redacted logs. Never log passwords, cookies, bearer tokens, provider keys, private learner messages or raw device credentials.
- Data minimization and retention/deletion policy, especially for minors. No audio/video retention by default.
- Strict request and upload size limits, MIME/content validation, signed short-lived object URLs and private buckets.
- AI quota guards must stop calls before any paid overage; when free quota is unavailable, return verified curriculum/offline fallback.
- Backup and restore drills; a provider's short instant-restore window is not an independent backup.

## 6. Open facts that code inspection cannot establish

- Whether the user has a zero-incremental-cost Ubuntu VPS and whether it is online, reachable, sufficiently resourced and safe to use.
- Whether a Neon/Supabase/PostgreSQL project already exists, its region, free-tier state, schema and backup status.
- Whether an external deployment already exists and which host/URL owns it.
- Whether the current SQLite files contain real learner/admin/device records and their row counts.
- Whether a live PostgreSQL database has already received the current SQLAlchemy schema.

These facts must be checked read-only before choosing a production database or running any migration. Do not request passwords or connection strings in chat. The owner can share redacted status output or use an authorized read-only connector/session.

## 7. Phase 0 result

Repository-only audit is complete enough to begin migration design, but not enough to provision or migrate a live database. Next implementation gate: confirm the current database schema and deployment/VPS facts, then add Alembic baseline and migration tests on `development`. No production cutover is authorized by this document.
