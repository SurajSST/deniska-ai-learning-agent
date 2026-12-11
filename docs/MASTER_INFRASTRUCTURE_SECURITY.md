# Master infrastructure and security baseline

This document records the security and infrastructure direction for the Deniska AI Learning Companion. The application remains a single modular FastAPI backend with the existing website and ESP32-S3 firmware clients. Do not create parallel backends or replace working modules without a reviewed migration.

## Core architecture

- Browser clients and ESP32 devices communicate with the FastAPI backend over HTTPS in production.
- The backend is the policy boundary: it authenticates users/devices, validates requests, enforces quotas, and calls AI providers.
- PostgreSQL is the target shared source of truth for student accounts, learning records, curriculum, and eventually device inventory and operational audit data.
- AI provider credentials remain server-side environment secrets. Never put provider keys in browser code, public configuration, firmware, SQLite settings, or Git.
- The ESP32-S3 is a peripheral/voice client. It must never contain administrator credentials, student session credentials, or AI provider keys.
- The ESP32-CAM is an optional separate camera client, not a replacement for the S3 controller.

## Implemented baseline in this change

- Rate-limit identity now uses the socket peer address only. `X-Real-IP` and `X-Forwarded-For` are not trusted directly because clients can forge them. If a reverse proxy is introduced, configure a narrowly scoped trusted-proxy layer before consuming forwarded addresses.
- CORS explicitly permits the device authentication header and Authorization header, with a bounded preflight cache.
- Student and admin response paths are marked `Cache-Control: no-store`.
- Additional browser isolation headers are sent: `X-Permitted-Cross-Domain-Policies: none` and `Cross-Origin-Resource-Policy: same-origin`.
- Environment examples document admin and device secrets without containing real values.
- Backend CI runs for pushes and pull requests targeting both `development` and `main`.

Existing controls retained include PBKDF2 password hashing, hashed student session tokens, HttpOnly cookies, CSRF checks, admin same-origin checks, provider key isolation, and parameter validation.

## Production requirements still to complete

These are intentionally not represented as complete merely because configuration placeholders exist.

1. **Central persistence:** migrate operational admin settings/audit and device registry/heartbeats from local SQLite files to the shared PostgreSQL database using explicit migrations and backward-compatible rollout.
2. **Per-device identity:** replace the single deployment-wide device token with provisioned device records, individually hashed/revocable credentials, scoped permissions, rotation, and enrollment/recovery procedures.
3. **Transport security:** require HTTPS for public APIs and certificate validation in firmware. Never ship the current HTTP LAN example as a public production endpoint.
4. **Shared rate limiting:** move admin/student/device rate-limit counters to a shared atomic store before running multiple backend instances. In-memory admin throttling is process-local.
5. **Secret operations:** configure production secrets in the hosting provider's encrypted environment settings; use separate values for development, preview, and production; rotate any credential that may have been exposed. Do not commit real `.env`, firmware `secrets.h`, or secret values.
6. **Database hardening:** use TLS database connections, least-privilege application credentials, connection pooling appropriate to the host, backups, and a tested restore procedure. Do not enable schema-changing migrations implicitly at application startup in production.
7. **Authorization review:** test object-level ownership on every student learning/progress endpoint and role boundaries for admin, teacher, student, parent, and device actors.
8. **Operational safety:** add structured redacted logs, request IDs, alerting, dependency/security scanning, backup monitoring, and a documented incident/recovery runbook.
9. **Abuse and privacy controls:** add request/body size limits, upload content validation, retention/deletion rules, and avoid logging passwords, tokens, student private content, or provider request headers.

## Release gates

A feature is not production-ready until all of the following are true:

- CI passes on the development branch.
- Authentication, authorization, CSRF, CORS, and rate-limit tests pass.
- No secret is present in tracked files or firmware images.
- Database migrations are reviewed and have a rollback/restore plan.
- ESP32 firmware validates TLS certificates and uses a revocable device credential.
- Public deployment has HTTPS, production environment secrets, and a tested health/readiness check.
- The change is reviewed on `development`; `main` is changed only after explicit owner approval.

## Free-tier and cost policy

Prefer free tiers and existing infrastructure, but do not promise unlimited free capacity or production-grade availability. Check current provider quotas and supported regions before provisioning. Never create a paid resource or enable billing without the owner's explicit approval.
