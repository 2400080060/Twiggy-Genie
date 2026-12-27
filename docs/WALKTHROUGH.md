# Walkthrough

The application serves the browser UI, REST API, authenticated MCP endpoint, and Groq-powered chat from one FastAPI service. The server owns user restrictions, cart totals, preview checks, and explicit order confirmation. The model does not receive the `place_order` tool.

For local setup and MCP connection details, see the repository [README](../README.md). Deployment is blocked until a reachable Google Cloud project and production PostgreSQL Secret Manager reference are configured; see [DEPLOYMENT](DEPLOYMENT.md) and [BLOCKERS](BLOCKERS.md).
