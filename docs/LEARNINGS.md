# Project learnings

## Keep secrets out of Git

- `.env.example` should contain blank values or placeholders. It is safe to commit because it documents names and defaults, not credentials.
- Put production credentials in the hosting provider's secret store. Twiggy Genie keeps `GROQ_API_KEY` as a sensitive Vercel Production variable; the key file remains local and ignored.
- Verify that the secret is configured by checking its name and target, and by testing the provider connection. Never print or commit the value.

## Configure service-to-service URLs for the hosting runtime

- `http://127.0.0.1:8080/mcp` works for local development but not from a Vercel function. Production chat needs an explicit `MCP_URL` that reaches the deployed authenticated MCP endpoint.
- Test the public project domain separately from per-deployment URLs because Vercel protection can apply differently to those hostnames.

## Keep provider models current

- A valid API key cannot make a retired model work. Groq returned 404 for the configured `llama-3.3-70b-versatile` model after its retirement.
- Check provider deprecation notices and tool-use support when a previously working chat starts failing. Twiggy Genie moved to `openai/gpt-oss-120b` and verified live MCP tool calls.
- Treat 429s as rate limits, keep retries bounded, and avoid retrying application tool execution or order placement.

## Verify the deployed path end to end

- A successful database connection test does not verify the hosted app by itself. Check health, authentication, search, MCP discovery, user isolation, and safe order-preview rules on the actual public deployment.
- Use production logs to confirm provider and model names, request outcomes, and startup health. Keep API keys, bearer tokens, and database URLs out of logs.
- Vercel's ingress may reject a spoofed `Host` before the FastAPI app sees it. Test application authentication through the real public hostname as well.

## Keep one source of truth

- Connect Vercel to the intended GitHub repository and branch so pushed changes deploy consistently.
- Record the live URL, database provider, runtime settings, tested behaviors, and remaining provider limits in deployment notes.
- This app uses one FastAPI service for the UI, REST API, chat, and MCP endpoint, with Neon PostgreSQL for persistent production data.
