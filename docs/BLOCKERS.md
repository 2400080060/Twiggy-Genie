# Remaining setup blockers

- Vercel CLI and MCP are authenticated. Project `twiggy-genie` is linked locally and connected to the GitHub repository, but not deployed; no deployment URL exists.
- The Vercel plugin installer cannot inspect Codex plugins. The documented standalone skills fallback was blocked by critical security audit findings, and no audit bypass was used.
- A production PostgreSQL `DATABASE_URL` must be configured in Vercel project settings as a secret; no production database URL was provided.
- Production `GROQ_API_KEY` is configured as a Vercel Secret. The local API key file stays untracked.
- Earlier full Groq evaluation was rate-limited; see `EVALS.md`.
