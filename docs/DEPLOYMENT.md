# Vercel setup and deployment status

## Agent setup (27 Dec 2026)

- Vercel CLI 69.10.0 is installed and authenticated as `pavan191sai-4065`.
- Global Codex MCP entry `vercel` points to `https://mcp.vercel.com`; OAuth succeeded. Read-only documentation search and `list_teams` both succeeded. The returned team is the Hobby team `pavan191sai-4065's projects`.
- `vercel setup plugin --agent codex --yes` failed even after Codex CLI login because the CLI could not inspect Codex plugins. The standalone skills install was blocked by skills.sh critical audit findings; audit bypass was not used.

## Project deployment

Vercel project `twiggy-genie` (`prj_lCBoFZDYREASYm2hR1R79RIXp7hP`) exists in the authenticated Hobby team and this local checkout is linked to it. It has no deployment URL, environment variables, or deployment timestamp. GitHub linking needs the Vercel GitHub integration, which is not installed. The app is one FastAPI service with same-origin frontend, REST, chat, and MCP routes.

Before deployment, configure `GROQ_API_KEY`, `DATABASE_URL` (production PostgreSQL), and required app settings as Vercel environment variables/secrets. Verify MCP streaming and database initialization in Vercel's Python runtime before production. Confirm Hobby plan limits in the dashboard. Do not put secret values in source or Git, and do not place a real restaurant order during verification.
