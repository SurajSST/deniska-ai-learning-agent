# Master Database and Zero-Cost Infrastructure Architecture

## Non-negotiable budget policy

- Total recurring hosting/database/storage/API budget: USD 0.
- Do not create paid resources, activate paid plans, enable automatic paid upgrades, or rely on trial credits.
- Treat free-tier quotas as hard limits. When a quota is exhausted, throttle, queue, disable the nonessential feature, or use an available free fallback. Never silently incur charges.
- Do not add a credit card or enable metered billing merely to unlock a feature.
- Re-check provider terms and quotas before provisioning; free plans change.

## Application shape

Keep one modular FastAPI backend, one browser frontend, one PostgreSQL master database, and one private object-storage bucket. Managers are modules inside the existing backend, not separate microservices.

- Frontend: Cloudflare Pages Free, subject to its current build and asset limits.
- Backend: existing zero-incremental-cost Ubuntu host only if its ownership, availability, and capacity are confirmed by a read-only audit. Otherwise evaluate Render Free for a sleeping FastAPI service. Render's free filesystem is ephemeral and its free Postgres expires after 30 days, so never use Render filesystem or Render Postgres as authoritative storage.
- Master database: Neon Free PostgreSQL is the leading candidate because the current SQLAlchemy application already supports PostgreSQL. Current published Free allowance: 1 GB storage/project, 100 compute-hours/project/month, 10 branches, 6-hour instant restore. Verify current quota before provisioning.
- File storage: Cloudflare R2 Free allowance may be used for private curriculum images, audio, PDFs, and generated assets. Current published allowance: 10 GB-month storage, 1 million Class A and 10 million Class B operations/month, free egress. Enforce quota thresholds and never allow paid overages.
- CI/CD: GitHub Actions on development. Keep main unchanged until explicit owner approval.
- AI: use only provider models with an actually available no-cost quota at request time. Keep a provider-neutral adapter in FastAPI; no provider keys in browser code or firmware. If free quota is unavailable, explain and fall back to verified curriculum content/offline functions rather than paid inference.
- Device networking: HTTPS REST first. MQTT is deferred until a genuinely free and supportable broker/host is available.

## Repository findings that affect the database plan

The existing application already has SQLAlchemy models for student accounts, sessions, daily AI usage, goals, learning records, curriculum sources, curriculum hierarchy, passages, terms, coverage, ingestion issues, questions, assessment attempts/answers, topic mastery, and study preferences.

However, admin settings/sessions/audit are currently stored in a local SQLite file, and device heartbeat/status is stored in a separate local SQLite file. These files are unsafe as authoritative production state on ephemeral/serverless hosting. Consolidate them into PostgreSQL before public deployment.

The database dependency currently creates tables automatically on request and performs additive schema alterations. Replace this production migration behavior with reviewed Alembic migrations. Never run unreviewed destructive or schema-changing migrations automatically at app startup.

## Master database domains

1. Identity and access: users, roles, role assignments, sessions, login attempts, password reset/verification state, account status, consent and privacy preferences.
2. Science academic structure: academic levels/grades, Science subjects, curriculum framework/version, source documents, curriculum nodes, learning outcomes, sections, passages, terms, reviewed questions and content verification history. Preserve existing curriculum tables and relationships.
3. Learning records: learner goals, study preferences, activities, attempts, answers, topic mastery, progress summaries and review schedules. All learner-owned records must be scoped to the authenticated user.
4. Devices: device registry, owner/student assignment, credential hashes, enrollment state, token rotation/revocation, firmware version, heartbeat, health and event history. Never store raw device secrets.
5. AI operations: provider/model catalogue, routing policy, provider availability, daily quotas, usage ledger, request metadata and redacted error events. Store secret references/configuration names only, never API key values.
6. Administration and audit: app settings, feature flags, admin sessions, audit events, maintenance state and configuration version history.
7. File metadata: object key, content hash, MIME type, size, owner, curriculum linkage, verification status and retention policy. Actual file bytes live in private object storage, not PostgreSQL.
8. Operations: migration version, backup manifest, restore test record and system health snapshots. Keep verbose logs outside the database and redact secrets/personal content.

## Key data rules

- Keep the existing Science Faculty scope; do not add unrelated faculties or duplicate subject branches.
- Use UUID identifiers, UTC timestamps, explicit foreign keys, unique constraints, indexes, and soft-delete/retention rules where legally and operationally appropriate.
- Use PostgreSQL transactions for usage counters, login throttles and device heartbeats; do not require a paid Redis service.
- Enforce role-based access in FastAPI and ownership checks on every student resource. Consider PostgreSQL row-level security only after tests prove the policy and migration behavior.
- Store passwords with a modern password hash, sessions as hashes, device credentials as hashes, and secrets only in host environment secret settings.
- Use pooled PostgreSQL connections for application traffic and a direct connection for Alembic migrations and database dumps.
- Keep curriculum source provenance and review state. AI-generated material must not become authoritative curriculum until reviewed.
- Do not log passwords, cookies, bearer tokens, API keys, student private messages, or raw device credentials.

## Backup and recovery under a $0 budget

- Neon Free instant restore is a short recovery window, not a complete independent backup strategy.
- Create periodic PostgreSQL logical exports using a direct connection and encrypt them before storage.
- Keep at least one encrypted backup outside the live database. A local offline copy is acceptable; an R2 copy is optional only while within its free allowance.
- Test restoration into a separate temporary free database before relying on a backup.
- Never put real student data, database dumps, or credentials in GitHub source control or ordinary CI logs/artifacts.
- If no free automated backup mechanism can be guaranteed, document the manual export procedure rather than claiming automatic backups exist.

## Zero-cost safety controls

- Set usage alerts and hard application-side limits below provider quotas.
- Disable nonessential uploads/AI calls before approaching a quota boundary.
- Do not use Render Free Postgres (30-day expiry), ephemeral local files, paid Redis, paid email, paid domains, or paid monitoring.
- Use provider subdomains; no domain purchase.
- Keep a simple dependency set and one backend deployment to minimize free compute usage.
- Public availability is best-effort on free tiers; sleep, cold starts, quota exhaustion and provider suspension must be visible to users.

## Phased implementation and release gates

### Phase 0 — Read-only audit
- Confirm whether a zero-incremental-cost Ubuntu VPS exists and inspect OS, CPU, RAM, disk, Docker, reverse proxy, ports, uptime and current workloads.
- Inspect existing deployment URLs and environment variable names without printing secret values.
- Confirm whether a PostgreSQL project already exists and identify its provider without exposing DATABASE_URL.
- Inventory current SQLite data and backup it before migration.

### Phase 1 — Master schema and migrations
- Produce an ER diagram and table inventory from existing SQLAlchemy models.
- Add Alembic and an initial baseline migration for existing tables.
- Add PostgreSQL-backed admin settings/sessions/audit and device registry/heartbeat models.
- Build tested, idempotent migration/import tooling for existing SQLite state.
- Verify row counts, constraints, rollback and restore before switching reads/writes.

### Phase 2 — Identity, security and device trust
- Add role and permission model without breaking current student login.
- Add individual device enrollment, hashed credentials, revocation and rotation.
- Test CSRF, CORS, object ownership, rate limits and admin boundaries.

### Phase 3 — Storage, AI and quotas
- Add private object storage with upload limits, content validation and signed URLs.
- Add provider-neutral AI routing with only available free models and a no-paid fallback.
- Add per-student and global AI quotas, cost/usage ledger and graceful exhaustion behavior.

### Phase 4 — Deployment and operations
- Choose backend host only after VPS audit and free-tier verification.
- Deploy static frontend, API and PostgreSQL without paid resources.
- Add health/readiness checks, redacted logs, quota dashboard, encrypted backups and restore drills.
- Run CI and integration tests on development; production release only after owner approval.

## Current status

The connected account has an existing empty Neon Free project. Historical Vercel deployment records exist, but the project is not available in the currently connected Vercel team and must be re-linked. No Render backend is provisioned, no database connection string has been configured, and no production database migration or data deletion has been authorized. See `docs/DEPLOYMENT_READINESS.md` for current findings. No paid resources were created by this plan.
