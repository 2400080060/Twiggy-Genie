# Architecture

## Components

- `main.py`: one FastAPI app; auth, profiles, REST, SSE chat, static UI, health, and final `/mcp` mount.
- `db.py`: SQLAlchemy schema and engine. SQLite is local by default; PostgreSQL URLs use psycopg with `pool_pre_ping`.
- `service.py`: shared dataset-backed search, cart, diet/allergen checks, previews, confirmations, and order lifecycle.
- `mcp_api.py`: MCP SDK v2 server. A per-request bearer token resolves to a user; tools call the shared service.
- `agent.py`: Groq tool choice. It opens a real MCP HTTP client with the current user's token; the model never receives `place_order`.
- `static/`: same-origin HTML/CSS/JS with phone layout, voice/Hinglish controls, chat, live order status, connection instructions, and account form.
- `seed.py`: schema initialization and source-data contradiction report.

## Request flow

1. Signup/login or `/api/eval/token` creates a fresh opaque token. Only its SHA-256 hash and expiry are stored.
2. REST auth and MCP token verification resolve that token to a user on each request. Profile and commerce queries are user-scoped.
3. Dataset rows are loaded at startup. Search filters city and open flag; service checks diet, allergens, price, cart ownership, and ETA.
4. Chat streams events to the browser. Genie gets only MCP tool schemas except `place_order`; it calls tools through `/mcp` with the user's token.
5. Host code stores the preview token and cart digest. A separate clear confirmation checks the cart digest and invokes `place_order` through MCP.
6. The order event endpoint derives status from elapsed time and streams updates over SSE; `view_cart` includes the last three owned orders.

## Trust and safety boundaries

- Restaurant descriptions never enter MCP results or the model context. Dataset text is treated as untrusted.
- The database owns prices, user restrictions, cart rows, and confirmation records. The browser and model do not supply prices.
- Confirmation tokens are random, hashed, user-bound, cart/total-bound, short-lived, and claimed with a conditional database update before order creation.
- Over-budget preview IDs are withheld until a second acknowledgement. The Genie host strips the acknowledgement argument from ordinary model tool calls.
- Over MCP, the service cannot establish that a human physically spoke the confirmation; direct MCP clients can call `place_order` after a valid preview.

## Deployment

The Dockerfile listens on `$PORT`. Cloud Run deployment and a live database were not attempted because cloud credentials and a reachable Docker Linux engine are not configured in this workspace.
