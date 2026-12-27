# Vercel setup and deployment status

## Agent setup (27 Dec 2026)

- Vercel CLI 69.10.0 is installed and authenticated as `pavan191sai-4065`.
- Global Codex MCP entry `vercel` points to `https://mcp.vercel.com`; OAuth succeeded. Read-only documentation search and `list_teams` both succeeded. The returned team is the Hobby team `pavan191sai-4065's projects`.
- `vercel setup plugin --agent codex --yes` failed even after Codex CLI login because the CLI could not inspect Codex plugins. The standalone skills install was blocked by skills.sh critical audit findings; audit bypass was not used.

## Project deployment

Vercel project `twiggy-genie` (`prj_lCBoFZDYREASYm2hR1R79RIXp7hP`) is connected to the GitHub repository and locally linked. Production `GROQ_API_KEY` is configured as a sensitive Vercel variable; its value was not displayed or decrypted. Production `MCP_URL` points chat to the public same-service `/mcp` route. The Neon integration supplies `DATABASE_URL` and supporting PostgreSQL variables to production, preview, and development. A local connection test completed `SELECT 1` successfully. The app is one FastAPI service with same-origin frontend, REST, chat, and MCP routes.

## Verified production deployment

- GitHub repository: https://github.com/2400080060/Twiggy-Genie
- Branch: `main`. Verified app logic commit: `908ce6a413e44f47d8c0ccc324b977b5e0cfcf47ec1877d9a6896b7598a2154b`. The documentation-only commit `01f97c07ae5cd4bb86660a2591dfae7131cc9c45d4341dff80fa6d5e2251c89d` also built to READY at 2026-12-27 16:51:48 UTC.
- Production URL: https://twiggy-genie-phi-rust.vercel.app
- Deployment created: 2026-12-27 16:45:22 UTC
- Vercel deployment ID: `dpl_4Ljg5R2HUXY4zFvf5KmxactnDZcn`
- Neon PostgreSQL connection: verified with `SELECT 1`; production signup, login, and restaurant search also succeeded.
- `/healthz` and `/` returned 200. Unauthenticated `/mcp` returned 401. Authenticated MCP initialization and discovery returned all eight commerce tools.
- Production startup log confirms Groq model `openai/gpt-oss-120b` without logging credentials. The previous `llama-3.3-70b-versatile` model returned 404 after retirement; production `GROQ_MODEL` now selects the supported tool-use replacement.
- Live checks passed: signup/login, authenticated Pune search, invalid Bearer rejection, cross-user order isolation, over-budget preview without initial confirmation, explicit acknowledgement, hard maximum enforcement, and single-use placement.
- `scripts/smoke.py` passed MCP discovery, budget cap, required-argument order lifecycle, REST auth, and user isolation before stopping at the external Host spoof check. Vercel ingress returned 404 for that spoofed host before the app; an invalid Bearer request on the real public host returned the expected 401.
- Live Groq chat successfully ran search, cart, and preview tools. During repeated checks Groq also returned transient 429 responses; retries are capped at five seconds per attempt.

Project deployment protection is enabled for per-deployment aliases; use the public project domain above for normal access. No real restaurant order was placed; the order-flow checks use the app's simulated lifecycle.
