# Deniska Bhattarai — Personal Website

A static, responsive personal and project website for Deniska Bhattarai, featuring the Deniska AI Learning Companion.

## Deploy to Vercel

1. Import or re-link the GitHub repository `projectdeniska-debug/deniska-ai-learning-agent` in the intended Vercel team. The current connected team does not return the project, so no preview is currently created on push.
2. Select the `development` branch for the initial preview deployment.
3. Set **Root Directory** to `website`.
4. Framework Preset: **Other**.
5. Build Command: leave empty.
6. Output Directory: leave empty (serve the static files from the project root).
7. Deploy.

The site is static HTML/CSS/JS and requires no frontend API keys. API and `/virtual-lab` rewrites depend on the FastAPI service being deployed; see `docs/DEPLOYMENT_READINESS.md` for the current preview blockers and backend URL wiring.

## Content accuracy

The page distinguishes completed foundation work from planned capabilities. Update the copy as project milestones are verified. Do not publish private device tokens, API keys, admin URLs, personal phone numbers, or home addresses.
