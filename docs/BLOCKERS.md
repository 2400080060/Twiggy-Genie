# Remaining setup blockers

- Vercel CLI and MCP are authenticated. Project `twiggy-genie` is created and locally linked, but not deployed; no deployment URL exists.
- Vercel project has no environment variables. GitHub linking requires installing the Vercel GitHub integration.
- The Vercel plugin installer cannot inspect Codex plugins. The documented standalone skills fallback was blocked by critical security audit findings, and no audit bypass was used.
- A production PostgreSQL `DATABASE_URL` must be configured in Vercel project settings as a secret; no production database URL was provided.
- Configure `GROQ_API_KEY` as a Vercel secret/environment variable. The repository only contains a blank placeholder; the local API key file stays untracked.
- Earlier full Groq evaluation was rate-limited; see `EVALS.md`.
