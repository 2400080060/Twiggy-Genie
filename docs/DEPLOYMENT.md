# Vercel setup and deployment status

## Agent setup (27 Dec 2026)

- Vercel CLI 69.10.0 is installed and authenticated as `pavan191sai-4065`.
- Global Codex MCP entry `vercel` points to `https://mcp.vercel.com`; OAuth succeeded. Read-only documentation search and `list_teams` both succeeded. The returned team is the Hobby team `pavan191sai-4065's projects`.
- `vercel setup plugin --agent codex --yes` failed even after Codex CLI login because the CLI could not inspect Codex plugins. The standalone skills install was blocked by skills.sh critical audit findings; audit bypass was not used.

## Project deployment

Vercel project `twiggy-genie` (`prj_lCBoFZDYREASYm2hR1R79RIXp7hP`) is connected to the GitHub repository and locally linked. Production `GROQ_API_KEY` is configured as a sensitive Vercel variable; its value was not displayed or decrypted. The Neon integration is connected and supplies `DATABASE_URL` and supporting PostgreSQL variables to production, preview, and development. A local connection test using the integration environment completed `SELECT 1` successfully. No application deployment URL or deployment timestamp exists. The app is one FastAPI service with same-origin frontend, REST, chat, and MCP routes.

Before deployment, verify the Vercel Python build/runtime and route handling, then confirm MCP streaming and database initialization in the deployed runtime. Confirm Hobby plan limits in the dashboard. Do not put secret values in source or Git, and do not place a real restaurant order during verification.
