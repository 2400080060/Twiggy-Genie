# Deployment status

- GitHub: pushed to `https://github.com/2400080060/Twiggy-Genie` on `main`; production includes the current Groq model and retry fix.
- Local validation before push: `py -m compileall -q .`, `node --check static/app.js`, MCP smoke tests, and Groq-stub agent tests passed. Docker image build was attempted but package installation failed after Docker build networking could not resolve `files.pythonhosted.org`.
- Vercel setup: CLI 69.10.0 authenticated as `pavan191sai-4065`; global Codex MCP OAuth succeeded; documentation search and team listing passed.
- Vercel project `twiggy-genie` (`prj_lCBoFZDYREASYm2hR1R79RIXp7hP`) is locally linked and connected to GitHub. Production `GROQ_API_KEY` is configured as a sensitive variable.
- Neon is provisioned and connected to the Vercel project. Integration supplies `DATABASE_URL` and related PostgreSQL variables to production, preview, and development. Both a local `SELECT 1` and production-backed signup/search/order checks succeeded.
- Live Vercel production URL: `https://twiggy-genie-phi-rust.vercel.app`. `/healthz` and `/` returned 200; unauthenticated `/mcp` returned 401. Production startup logs report Groq `openai/gpt-oss-120b`.
- Live verification passed signup/login, authenticated Pune search, all eight MCP tools, user isolation, invalid Bearer rejection, and over-budget acknowledgement/hard-cap/single-use flow. The broad smoke script stopped at its external-Host spoof check because Vercel ingress returned 404 before the app; the same invalid token on the public host returned 401.
- Chat now uses the deployed authenticated MCP URL. The retired Groq model returned 404; the replacement model completed live search, cart, and preview calls. Transient Groq 429 retry waits are capped at five seconds.
- Optional Vercel agent-plugin setup remains unavailable: plugin inspection failed, and the standalone skills installer reported critical audit findings; no bypass was used.
- Secret scan of staged project files found no API-key, private-key, or bearer-token patterns. Local `.env` key files, SQLite databases, and evaluation JSONL files are excluded.
