# Blockers

- Groq settings are present in the user's ignored local `.env/api_key.md`. Groq returned HTTP 429 during the latest full run; 36 intents were provider-unavailable after bounded retries. See `EVALS.md`.
- Docker Desktop's Linux engine is unavailable, so a container build was not verified.
- No Cloud Run account/project credentials or live Neon database URL are configured, so deployment and live MCP checks remain outstanding.
- Browser visual inspection could not be completed because the available browser automation helper failed to attach/capture both the in-app tab and the selected Chrome window. The HTML and static asset routes returned HTTP 200 and the JavaScript syntax check passed.
