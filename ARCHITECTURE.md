# Architecture

## Service diagram

```mermaid
flowchart LR
  Browser[Browser UI] -->|same-origin REST / SSE| API[FastAPI service]
  MCPClient[Authenticated MCP client] -->|Bearer token| MCP[/MCP endpoint/]
  API --> Chat[Groq chat/tool selection]
  Chat -->|MCP_URL + user's token| MCP
  API --> Service[Shared commerce rules]
  MCP --> Service
  Service --> DB[(Neon PostgreSQL in production)]
  Service --> Data[Supplied restaurant and dish dataset]
```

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

## Data model

- `User` owns a profile, hashed API tokens, cart rows, orders, and chat conversations.
- `Restaurant` owns many `Dish` rows. The supplied dataset seeds these tables on startup when empty.
- `CartItem` is scoped to a user and restaurant; `Order` and its items keep the user, restaurant, quantity, and server-calculated price snapshot.
- `Conversation` stores bounded chat history and host-only preview state, including the cart digest and short-lived confirmation reference.

## Trade-offs

- One FastAPI deployment keeps UI, REST, chat, and MCP same-origin and shares one set of server-side commerce rules. It couples their scaling and release cadence.
- PostgreSQL is used in production for persistent multi-user state; SQLite stays as a simple local default.
- Chat asks Groq to choose tools, while Python/MCP performs all data access and safety checks. This adds a network round trip but keeps prices, ownership, and confirmation checks out of model control.
- Restaurant availability and pricing come from the supplied static dataset, so the app simulates ordering and does not connect to restaurant systems.

## Deployment

Production is deployed as one FastAPI service on Vercel, with Neon PostgreSQL and a sensitive Groq key configured in Vercel. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for live verification and deployment details.
