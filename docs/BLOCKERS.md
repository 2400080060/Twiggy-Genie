# Remaining setup blockers

- Vercel CLI and MCP are authenticated. Project `twiggy-genie` is linked locally and connected to the GitHub repository. Neon is provisioned and its `DATABASE_URL` was verified with a successful `SELECT 1`; the app is not yet deployed and has no deployment URL.
- The Vercel plugin installer cannot inspect Codex plugins. The documented standalone skills fallback was blocked by critical security audit findings, and no audit bypass was used.
- The remaining deployment blocker is verifying the Vercel Python build/runtime and app routes. Neon integration has already supplied database variables to production, preview, and development.
- Production `GROQ_API_KEY` is configured as a Vercel Secret. The local API key file stays untracked.
- Earlier full Groq evaluation was rate-limited; see `EVALS.md`.
