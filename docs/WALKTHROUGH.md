# Walkthrough

The application serves the browser UI, REST API, authenticated MCP endpoint, and Groq-powered chat from one FastAPI service. The server owns user restrictions, cart totals, preview checks, and explicit order confirmation. The model does not receive the `place_order` tool.

For local setup and MCP connection details, see the repository [README](../README.md). The live Vercel app is available at [twiggy-genie-phi-rust.vercel.app](https://twiggy-genie-phi-rust.vercel.app), backed by Neon PostgreSQL. Production health, signup/login, restaurant search, authenticated MCP discovery, user isolation, and order safety checks passed. See [DEPLOYMENT](DEPLOYMENT.md) for the full verification record.
