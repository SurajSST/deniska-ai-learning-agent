# Deniska Deployment Readiness

- Checked: 2026-12-11
- Repository: `projectdeniska-debug/deniska-ai-learning-agent`
- Source branch: `development`
- Budget: NPR 0 / USD 0; preview and learning project only.

## Current state

- The `development` baseline at the start of this update was `4f6b22aa950e0f1335a2daa01544fd32f09cb996`. These voice/camera source changes are local review work; `main` was not changed.
- Vercel shows historical deployment records, but the connected team currently lists no project by this name and a direct project lookup returns 404. No preview was created for the new `development` commit. Re-link or import the repository into the correct Vercel team before expecting previews. The Vercel Hobby plan is limited to personal, non-commercial use.
- `render.yaml` describes a Python FastAPI web service named `deniska-learning-api`, but no Render service is provisioned for this repository and the connected Render workspace has not been confirmed.
- Neon already has a Free PostgreSQL project in Singapore. It is empty, and this app has no database connection string configured. The inspected endpoint reports `suspend_timeout_seconds: 0`; set and verify a short idle autosuspend (5 minutes) before connecting the app so idle compute does not run unnecessarily.
- No AI provider is approved for public use by this plan. Keep AI calls off unless a no-card, no-billing quota and student-data policy are confirmed. OpenAI API usage is metered and is outside the NPR 0 stack.
- Google APIs do not currently provide a durable no-billing route for this project: Custom Search JSON is closed to new customers and scheduled to end on 2027-01-01; Vision and Speech-to-Text have metered overages; Text-to-Speech requires billing. Gemini is unavailable for this student-facing service under its current API age terms. See `docs/LIVE_VOICE_READINESS.md`.
- The prior firmware versions were identified on S3 COM8 and camera COM3. This update's S3 and camera builds compile, but the new pin mapping/startup fix has not been flashed: COM3 enumerates as CH340 yet the ESP32-CAM gives no serial response. The owner reports the camera reset button is damaged; camera UART and Wi-Fi therefore remain unverified. No NVS erase occurred. The startup greeting header is restored byte-for-byte to the earlier approved version; the audio archive is unchanged, and CI no longer regenerates the greeting. The S3 has not yet been paired with an account device ID.
- Native voice start is blocked in the student UI and server until an eligible provider is enabled. Seven focused live-voice tests pass; device-route tests could not be collected with the available system Python because SQLAlchemy is not installed. No service was deployed and no database schema or user data was changed during this review.
- No service was deployed and no database schema or user data was changed during this review.

## Recommended preview stack

| Component | Plan | Use | Limits to plan around |
|---|---|---|---|
| Static website | Vercel Hobby project after re-linking | Personal, non-commercial preview | Do not use under Hobby for commercial or organizational use. No project is currently available through the connected Vercel team. |
| FastAPI | Render Free web service, if the correct workspace is confirmed | Short-lived preview and integration work | Sleeps after 15 minutes idle, may take about a minute to wake, and has an ephemeral filesystem. Render says Free instances are for testing/hobby projects, not production. |
| PostgreSQL | Existing Neon Free project | Persistent app records after migration | 1 GB storage and 100 CU-hours per project/month; keep the 0.25 CU minimum and a 5-minute idle suspend setting, then monitor quotas. |
| AI | Disabled pending provider review | No paid fallback | Never send student data, voice, or camera frames to an unverified provider. |

This is a best-effort preview stack, not an always-on production service. Keep uploads, audio/video retention, live voice and camera relay disabled until their privacy, quota and reliability requirements are reviewed.

## Required before a preview can work end to end

1. Keep runtime state off the backend filesystem. Move admin settings/sessions/audit and device heartbeat state from SQLite to PostgreSQL.
2. Add a reviewed Alembic baseline and migrations. Remove request-time table creation and schema alterations from production startup. Test migration and rollback against a disposable database branch before using the existing database.
3. Confirm the Render account/workspace, then provision only the Free service from `render.yaml` and verify the no-payment, no-billing path. Set `DATABASE_URL` as a secret in the service dashboard; use a pooled Neon URL for app traffic and a direct URL only for migrations. Never commit or print either URL.
4. Update `website/vercel.json`: its current API rewrite destination points at an old Vercel API hostname that is not the selected backend. Replace it only after the Render service URL is confirmed. Check WebSocket routing separately before enabling live voice.
5. Set explicit allowed frontend origins, payload limits, rate limits, secure-cookie behavior and a health/readiness check. Keep live voice disabled, including its free-tier confirmation gate, until provider limits and student-data terms are verified.
6. Check Render and Neon usage regularly. Never add a payment method, enable billing, upgrade, or add a paid fallback to resolve a quota limit.
7. Run the existing CI and appropriate backend/frontend/firmware checks on `development`; review the preview and privacy settings before any production decision.

## Files excluded from the source push

- `.env` files other than committed placeholder examples, local credentials, and local hardware pin overrides.
- Generated build/cache output, local databases/uploads, and the untracked `firmware/esp32-s3/src/audio_stream.cpp.volume-backup` file.

The owner explicitly authorized private-repository storage of the supplied voice assets. `firmware/deniska-audio-review.zip` and `firmware/esp32-s3/src/startup_greeting_data.h` are already tracked. Do not alter the greeting data or speaker settings during firmware work.

## References checked

- Vercel Hobby plan and use terms: https://vercel.com/docs/plans/hobby and https://vercel.com/legal/terms
- Render Free limitations: https://render.com/docs/free
- Neon Free limits and scale-to-zero: https://neon.com/blog/neon-free-plan-1-gb-per-project and https://neon.com/faqs
- OpenAI API pricing: https://platform.openai.com/pricing/
