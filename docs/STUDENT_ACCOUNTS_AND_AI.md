# Student accounts and AI agent service

## Architecture

- Website: Vercel static project, `website/`.
- API: separate FastAPI Vercel project, repository root entrypoint `main:app`.
- Database: PostgreSQL, configured using `DATABASE_URL`. SQLite is for local tests only; do not use serverless filesystem storage for student accounts.
- Student identity: email/password, PBKDF2-HMAC-SHA256 password hashes with per-account random salts, 14-day opaque HttpOnly session cookie, hashed session token at rest, and CSRF token.
- Quotas: per-student daily AI request and estimated-token reservations are committed before calling the model. Defaults are 20 requests and 20,000 estimated tokens per UTC day. Provider failures still consume the reservation to prevent retry abuse.
- AI: server-only API key via `AI_API_KEY`; no provider key is sent to the browser.

## Required production environment

```text
APP_ENV=production
DATABASE_URL=<PostgreSQL connection string>
FRONTEND_ORIGINS=https://deniska-ai-learning-agent.vercel.app
AI_PROVIDER=openai
AI_API_KEY=<server-side provider key>
AI_MODEL=<model name>
AI_BASE_URL=<only for non-OpenAI OpenAI-compatible endpoints>
STUDENT_DAILY_AI_REQUESTS=20
STUDENT_DAILY_TOKEN_BUDGET=20000
```

Use a pooled PostgreSQL connection string where available. Keep database credentials and model keys encrypted in the API project's environment settings. Do not commit `.env` files.

## API

- `GET /health`
- `GET /api/v1/agents`
- `POST /api/v1/student/auth/register`
- `POST /api/v1/student/auth/login`
- `GET /api/v1/student/auth/me`
- `PATCH /api/v1/student/auth/profile` (CSRF required)
- `POST /api/v1/student/auth/logout` (CSRF required)
- `POST /api/v1/agents/run` (student session and CSRF required)

Vision uploads accept JPEG, PNG or WebP up to 2 MB. The selected provider model must support image input.

## Important limitations

- Email verification and password recovery are not yet implemented. Accounts are therefore not verified by email.
- Quotas count requests and estimated tokens, not provider-reported exact token usage or monetary spend. Configure a provider-side spending cap as an additional safeguard.
- Conversation prompts and answers are not persisted. Student account profiles, session hashes, daily usage counters and rate-limit hashes are persisted.
- AI-provider keys are configured by an administrator; students cannot choose arbitrary provider URLs.
- Review current CDC/NEB/IOE/MEC material before treating generated content as official curriculum or past-paper content.
- SQLite is used by the automated test suite only. Production requires PostgreSQL.
