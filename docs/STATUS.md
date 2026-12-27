# Deployment status

- GitHub: pushed to `https://github.com/2400080060/Twiggy-Genie` on `main`; latest commit is `252661b`.
- Local validation before push: `py -m compileall -q .`, `node --check static/app.js`, MCP smoke tests, and Groq-stub agent tests passed. Docker image build was attempted but package installation failed after Docker build networking could not resolve `files.pythonhosted.org`.
- Vercel setup: CLI 69.10.0 authenticated as `pavan191sai-4065`; global Codex MCP OAuth succeeded; documentation search and team listing passed.
- Vercel project: not linked or deployed. No public deployment URL or deployment timestamp exists. The Vercel plugin was blocked by Codex plugin inspection; standalone skills install was blocked by critical audit findings.
- No production PostgreSQL URL or Vercel secret is configured.
- Secret scan of staged project files found no API-key, private-key, or bearer-token patterns. Local `.env` key files, SQLite databases, and evaluation JSONL files are excluded.
