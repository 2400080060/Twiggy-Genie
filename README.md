# Twiggy Genie

Single-service FastAPI app with dataset-backed food search, authenticated commerce, and an MCP Streamable HTTP endpoint.

## Local run

Requires Python 3.12 or newer.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env.local
py seed.py
py -m uvicorn main:app --host 0.0.0.0 --port 8080 --env-file .env.local
```

The dataset ZIP is read on first start. SQLite is the local default. Set `DATABASE_URL` to a PostgreSQL URL for deployment. `PORT` is used by the Docker entrypoint. Existing Groq settings are read from `.env/api_key.md` if that ignored local file exists.
The browser app is served at `/`. Signup and login use Argon2 password hashes; the demo button creates an evaluation profile.

### Create an account and log in

There are no shared demo credentials. Open `/` and choose **Create account** to set your name, email, password, city, and food preferences. Log out and use **Log in** with the same email and password to test returning-user authentication. For local API checks, the signup endpoint is `POST /api/auth/signup` and login is `POST /api/auth/login`; both return a bearer token. Do not put real credentials in screenshots or commits.

## Evaluation token and MCP

Create a fresh token:

```powershell
Invoke-RestMethod -Method Post http://localhost:8080/api/eval/token -ContentType 'application/json' -Body '{"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}'
```

Connect an MCP client to `http://localhost:8080/mcp` and send `Authorization: Bearer <token>`. The eight commerce tools are `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`.

## Verification

```powershell
py scripts/smoke.py --base-url http://127.0.0.1:8080
py scripts/test_agent.py
py evals/run.py --base-url http://127.0.0.1:8080
```

The smoke run uses a real MCP SDK client and a fresh token. It completes an order using required arguments only, then checks ownership, an allergen alias, budget acknowledgement, and an explicit hard cap.
`test_agent.py` stubs Groq responses while exercising the real MCP HTTP client and host confirmation gate. It does not send a request to Groq.

## Assumptions and limits

- ETA uses preparation time plus haversine travel time at 20 km/h from the mean coordinates of restaurants in the user's city. A city centre proxy is used when the token has no address.
- Order status advances deterministically every 45 seconds. Cancellation is permitted before PREPARING.
- Live deployment: [Twiggy Genie on Vercel](https://twiggy-genie-phi-rust.vercel.app). See [`docs/STATUS.md`](docs/STATUS.md) for tested features and known limits. The API cannot prove a human confirmed an MCP order; it validates a fresh, user-bound preview token.
- AI chat uses Groq only (`GROQ_API_KEY`, with optional `GROQ_MODEL` and `GROQ_BASE_URL`). The app reads these from `.env/api_key.md` locally; without a Groq key, commerce REST and MCP remain usable.
- Voice input supports en-IN and hi-IN where the browser supports Web Speech. It fills the composer and still needs a send tap; spoken replies are optional.
- The cart shows three recent orders and the order preview includes a rule-by-rule safety receipt. Connect assistant details are available from the profile panel.

## Deployment

The live Vercel app is at [https://twiggy-genie-phi-rust.vercel.app](https://twiggy-genie-phi-rust.vercel.app). Deployment configuration and verification details are in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).
Project setup lessons are collected in [`docs/LEARNINGS.md`](docs/LEARNINGS.md).

## AI usage log

Groq is used for chat tool selection and natural-language replies. The model receives the available MCP tool schemas, except `place_order`; the host validates previews and handles explicit confirmation. Chat uses the authenticated same-service MCP endpoint. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for the active model and provider limits.

## Submission summary

Twiggy Genie is a single FastAPI service backed by the supplied restaurant and dish data.
The server owns user restrictions, prices, carts, and order confirmation checks.
The MCP endpoint exposes authenticated commerce tools; production uses Vercel and Neon PostgreSQL.
