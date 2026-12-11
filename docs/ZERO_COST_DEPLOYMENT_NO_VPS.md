# Zero-Cost Deployment Plan (No VPS)

Decision date: 2026-11-20
Repository: `projectdeniska-debug/deniska-ai-learning-agent`
Implementation branch: `development` only.

## Non-negotiable budget policy

- Maximum spend: NPR 0 / USD 0.
- Do not add a payment method/card to hosting or AI provider accounts.
- Do not activate trials, paid subscriptions, paid plans, metered services, auto-upgrades, or paid fallback models.
- If a free allowance is exhausted, suspend the affected feature/service until the allowance resets. Do not incur an overage.
- No Ubuntu VPS will be inspected, used, or deployed to.
- Do not create cloud resources until the owner explicitly authorizes account provisioning.

## Selected free-first layout

| Layer | Candidate | Purpose | Guardrail |
|---|---|---|---|
| Source and CI | Existing GitHub repository | Source of truth, tests, development workflow | Keep main untouched; deploy from development only after verification |
| Frontend | Vercel Hobby project after re-linking | Static website and browser app | Personal/non-commercial use only; current connected team does not return this project |
| FastAPI backend | Render Free Web Service (candidate) | Existing Python/FastAPI API | Preview/testing only; workspace must be confirmed and no paid plan selected |
| Master database | Existing Neon Free PostgreSQL project | One authoritative relational database | Autosuspend and quota controls must be verified before connecting the app |
| Object/file storage | Deferred | Uploaded PDFs, images, audio | Do not enable user uploads until a storage provider with a no-bill hard stop is confirmed |
| AI inference | Free API quotas only, provider-neutral router | Optional tutoring and specialist agent responses | No paid fallback; when all free quota is exhausted, fall back to reviewed curriculum/search and explain temporary AI unavailability |

This is the selected free-first layout for a limited preview. Current account and service readiness is tracked in `docs/DEPLOYMENT_READINESS.md`.

## Why these choices

### Vercel Hobby for the static frontend

Use the existing Vercel project for the static website preview only while the project remains within Hobby's personal/non-commercial terms. If the project is used commercially or for an organization, stop and choose a plan that permits that use. The current Vercel preview is blocked, and the frontend API rewrites must point to the actual backend before end-to-end checks.

### Render Free for the current FastAPI application

Render documents free Python web services. A free service sleeps after 15 minutes without inbound traffic and takes about a minute to restart. Its filesystem is ephemeral: local SQLite, uploads and other runtime file changes are lost on restarts, redeploys or spin-down. Free instances receive 750 instance-hours/month. Exceeding outbound bandwidth can generate supplementary charges if a payment method is on file; without a payment method Render says it suspends free services for the rest of the month instead. Therefore:
- Do not add a payment method.
- Do not use Render local SQLite or local filesystem for persistent data.
- Use external PostgreSQL for persistent records.
- Monitor bandwidth and build minutes.
- Treat Render Free as a constrained early deployment, not guaranteed always-on production.
- If the service is suspended, wait for quota reset or keep development/testing local; never upgrade.

### Neon Free PostgreSQL

Use the existing Neon PostgreSQL project as the master database. Current published Free plan: 1 GB storage/project, 100 CU-hours/project/month, up to 2 CU autoscaling, and a 6-hour instant restore window. The inspected endpoint currently reports `suspend_timeout_seconds: 0`; correct and verify scale-to-zero settings before the app connects. Do not depend on object storage until its account-level usage and overage behavior are verified for a hard $0 policy.

Implement application-level safety caps below provider limits:
- Set warning thresholds at 70% and 85%.
- At 90%, disable nonessential writes, imports and AI calls; preserve login and essential learning reads where possible.
- At 95%, switch to read-only learning mode and reject uploads/imports.
- Never attempt a plan upgrade.
- These are application safeguards, not provider-enforced billing caps; keep payment methods absent.

A 6-hour instant restore is not an independent backup. Add encrypted periodic database exports to an owner-controlled local copy, and test restore. Do not store student records in GitHub.

## Features deliberately deferred

- Student file uploads, audio/video recording retention and large PDF archival.
- Public image/media bucket and any storage service with unclear overage behavior.
- Paid AI models or any provider that requires a billing method for the selected API.
- Background workers, scheduled jobs or persistent processes that exceed free compute.
- Any architecture that requires an always-on paid server.

Until private object storage with a safe no-bill stop is verified, use curated/static course assets deployed with the frontend within file-size limits. Do not put private learner uploads in the public website repository.

## FastAPI compatibility and deployment gate

The existing app is a conventional FastAPI/SQLAlchemy application. Render Free can run Python web services, so this is the least disruptive candidate. Before any deployment:
1. Add Alembic migrations and remove request-time `create_all` / schema alterations from production execution.
2. Move admin settings/sessions/audit and device state from local SQLite into PostgreSQL with a tested import and rollback path.
3. Add per-device revocable credentials.
4. Add deployment health checks, CORS/HTTPS configuration, rate limits and strict upload limits.
5. Confirm that all persistent state is in PostgreSQL; ephemeral local filesystem must contain only disposable cache/temp files.
6. Run CI on `development`; only deploy a tested commit after explicit approval.

Cloudflare Workers Python can run FastAPI via ASGI, but its Free plan has a 10 ms CPU limit per invocation, 128 MB memory and 100,000 requests/day. The existing app uses SQLAlchemy/PostgreSQL and multiple dependencies; Workers would require a separate compatibility and database-connectivity engineering project. Do not treat it as a drop-in host or start a migration to Workers without a dedicated proof of concept.

Hugging Face Spaces is not selected as the free Docker backend: current official documentation says Docker/Gradio compute Spaces require a paid subscription for personal accounts, despite the CPU Basic hardware itself being described as free. Static Spaces remain free but do not host this FastAPI backend.

## Current action status

- VPS: explicitly excluded by owner.
- Vercel: historical deployment records exist, but the current connected team returns no matching project; no preview was created for the new development snapshot.
- Neon project: existing Free project in Singapore, currently empty; no connection string was added to the app.
- Render service: not provisioned; the connected Render workspace still needs to be confirmed.
- Cloudflare Pages: not selected.
- No hosting service was deployed or changed during this audit.
- File uploads: remain disabled/deferred for public deployment.
- Database migration: not run.
- Main branch: unchanged.

## References

- Vercel Hobby plan: https://vercel.com/docs/plans/hobby
- Vercel Hobby terms: https://vercel.com/legal/terms
- Render free services and limits: https://render.com/docs/free
- Render billing FAQ: https://render.com/docs/faq
- Neon Free plan: https://neon.com/blog/neon-free-plan-1-gb-per-project
- Cloudflare Python Workers FastAPI: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Hugging Face Spaces overview: https://huggingface.co/docs/hub/spaces-overview
