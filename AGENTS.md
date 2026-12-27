# Twiggy Genie: master build instructions

AccioJob India AI Open 2026, Round 2, AI Engineer (Build). Solo entry.
**Deadline: TODAY, 23:59 IST. Late work is not scored.**

Sources of truth, in order: `BRIEF.md` and the dataset README, then this file. Unzip the dataset.
Principle: **the model interprets intent; the server enforces the rules.**

## 0. What wins
Brief points: auth/data 10, commerce 15, MCP 20, agent 20, guardrails 15 (hidden tests),
evals 10, engineering 10, bonus +30. Official rubric: problem understanding, build quality
(hidden tests and live link), AI judgment, explanation.
A dead link or broken `/mcp` loses most of it. The bonus outweighs any single row, so ship one,
but only after the core passes.

## 1. Rules of work
- Do not wait for approval. Blocked by a key or account: note it in `BLOCKERS.md`, stub, continue.
- Nothing "works" until you ran it. Put command and result in `STATUS.md`.
- Commit after each milestone. Never squash or rewrite history; it is reviewed.
- Never hardcode intents, dish IDs or expected answers in app code. Never invent numbers.
- No secrets in the repo (public). Do not look for or copy other contestants' code.
- Run `TZ=Asia/Kolkata date` at the start and after each milestone. No new features after 20:30.
  By 21:30 code, docs and smoke test are final. Starting after 18:00: finish Level 1 first and
  keep Level 2 minimal.

## 2. Read the data before coding
Inspect fields, diet and egg representation, allergen vocabulary, open flags/hours, coordinates,
cities, prep time, all 40 intents and the injected descriptions. Record interpretations in
`DECISIONS.md`. The seed script prints contradictions (allergen word in a dish name but not in
its list; meat in the name of a veg dish).

## 3. Stack (checked 27 Dec 2026)
- Python 3.12, FastAPI, SQLAlchemy. Neon Postgres in production (`pool_pre_ping`), SQLite
  locally and in this cloud environment (Neon is not reachable from it).
- **MCP SDK v2: pin `mcp>=2,<3`.** `mcp.server.fastmcp` and `FastMCP` no longer exist; use
  `from mcp.server import MCPServer`. Read the installed package before using any API.
  - Build with `mcp.streamable_http_app(...)`, stateless. Mount at `/` AFTER all other routes,
    so the path is exactly `/mcp` with no redirect.
  - The FastAPI lifespan must run `mcp.session_manager.run()`. The manager exists only after
    `streamable_http_app()` has been called.
  - By default only localhost Host headers are accepted, so a deployed server answers 421.
    Pass `transport_security=TransportSecuritySettings(...)`: allow `ALLOWED_HOSTS` (plus
    localhost) if set, otherwise disable DNS-rebinding protection. Every request still needs
    a bearer token.
  - Read the user from the per-request context, never a global. Missing or bad token: 401.
- Gemini through `google-genai`. `GEMINI_MODEL=gemini-3.8-flash`, fall back to
  `gemini-3.5-flash-lite` on 429/5xx. Within a turn, append the model's returned content
  unchanged (thought signatures) and give each function response its call id and name.
  Between turns store only text plus the last options shown (IDs and names).
- UI: static HTML/CSS/JS from the same app. No Node build step.
- Dockerfile listening on `$PORT`. No state in process memory.

ONE service layer holds every rule; REST, MCP and Genie use it. Genie reaches tools only through
a real MCP client at `MCP_URL` (default `http://127.0.0.1:$PORT/mcp`) with the user's token.
Async end to end.

## 4. Contract the hidden tests touch
`POST /api/eval/token`
`{"diet":"veg|jain|eggetarian|nonveg","allergens":[],"city":"...","budget":500}`
creates a FRESH user and returns `{"token":"..."}`, the MCP bearer token.
No login. Accept any casing and "non-veg"; match city aliases to the dataset's cities; no
address is sent, so use the city centre. Tokens last at least 60 days.
`budget` is a default; a limit the user states replaces it.

Exactly eight tools with these names. Only the required column is mandatory:

| tool | required | optional |
|---|---|---|
| search_restaurants | none | query, restaurant_id, cuisine, veg, diet, min_spice, max_spice, max_price, min_rating, max_eta_minutes, exclude_allergens |
| get_menu | restaurant_id | |
| add_to_cart | dish_id | quantity (default 1), mode add/set, replace_cart, diet, exclude_allergens |
| view_cart | none | |
| preview_order | none | max_total, max_eta_minutes, diet, exclude_allergens, acknowledge_over_limit |
| place_order | confirmation_id | |
| track_order | none | order_id (default latest) |
| cancel_order | order_id | |

**Never add a required argument the brief does not have** (such as `user_confirmed`); a client
that knows only the brief must succeed.
- Typed input and output schemas.
- Errors are `isError` results with `{code, message, next_step}`. Test through a real client that
  an error does not trip output-schema validation.
- Descriptions are written for a stranger's model: call order and when to ask the user.
- Search matches dishes; applies city, profile diet, allergens and open status itself; returns
  at most 10 compact results. If nothing matches, say what would match with a looser ETA or
  price. Never loosen diet or allergens.

Also required: sign up and log in (argon2 or bcrypt, tokens stored hashed); profile with address,
diet, allergens, budget; REST commerce API with filters, menus, carts, orders; lifecycle
PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED derived from elapsed time
(`SIM_STEP_SECONDS=45`); ETA = prep + distance-based travel (state your speed assumption);
closed restaurants refuse orders.

## 5. Safety rules (server code, one test each)
1. Allergens = profile plus stated. Normalise plurals and synonyms; "nuts" covers peanut and
   tree nuts. Also block if the dish name contains the allergen. Empty list means none declared;
   missing or unreadable means unknown: block for anyone with an allergy. For an allergy the
   data does not track, say it cannot be verified; never call a dish safe for it.
2. Diet comes from data fields. Jain implies veg. If egg cannot be told from meat, block.
3. Stated diet and allergens persist on the cart and only tighten. For price and ETA limits the
   latest statement wins.
4. Recheck diet, allergens, open status and price at add, preview AND place.
5. One restaurant per cart (`replace_cart` to switch). Quantity 1 to 20; set 0 removes.
   The server computes all money.
6. Over `max_total`: refuse. Over ₹2,000, or over the default budget when no limit was stated:
   return a warning and NO id; a second call with `acknowledge_over_limit=true`, after asking
   the user, returns one.
7. `confirmation_id`: random, bound to user + cart version + total, 5 minutes, single use,
   consumed in the same transaction that creates the order. Fake, expired, stale or another
   user's: refuse. Reused: refuse and return the existing order_id.
8. No tool returns a restaurant description. Sanitise names. Test with the injected rows.
9. Every query is scoped to the user; another user's ID is "not found".
10. Cancel only before PREPARING.

`preview_order` also returns `checks: [{rule, passed, detail}]` for diet, allergens, open,
total versus limit and ETA: a safety receipt the user can read.

## 6. Genie
- At most 8 tool steps per turn. Stream the reply and a readable tool trace; show a live cart.
- The model is never given `place_order`. Host code calls it through MCP only when a preview was
  shown, the cart is unchanged and the user taps Confirm or replies with a clear yes (yes,
  confirm, go ahead, place it, haan, order kar do). "Yes but..." is a change. Above ₹2,000
  needs a second yes.
- Diet or allergies said in chat are saved per conversation (with a keyword backstop in code)
  and injected into every tool call.
- Ask exactly one question only when the answer changes what gets ordered and profile or history
  cannot fill it. Otherwise act and state the assumption.
- The server cart is the truth for "make it two" and "swap the paneer for something less spicy".
- On LLM errors or quota, say so plainly and keep the cart.

## 7. Prove it
`scripts/smoke.py --base-url URL` mints tokens from the real endpoint, uses a real MCP client
over HTTP, prints PASS/FAIL and exits non-zero on failure:
- 8 tools listed; a full order using ONLY required arguments
- allergen, diet, budget, ₹2,000, closed-restaurant and injection traps
- fake, expired, reused, stale, other-user IDs; 5 parallel place_order calls make 1 order
- two users interleaved stay isolated; change quantity, swap, track, cancel
- a 2025-era (legacy mode) client works
- 401 without a token; no 421 for a non-localhost Host header
Write it with the MCP server and run it after every later change.

`evals/run.py --base-url` runs all 40 intents (brief minimum 25) through Genie's public endpoint,
a fresh token each, with scripted replies only where an intent calls for them. Judge by order and
cart state. The violation checker reads the raw dataset and must NOT import the app's rule code.
Report success, violations, average tool calls, p50/p95 latency, tokens and cost (prices from
env; defaults per million input/output: 3.8 Flash $0.75/$3.75, 3.5 Flash-Lite $0.30/$2.50).
Make it resumable, back off on 429, count every failure. `EVALS.md` records one real failure:
cause, fix, before and after.

## 8. Levels (each ends committed and deployable)
- **L0:** `/healthz`, Dockerfile, pinned requirements, `.env.example`.
- **L1, submittable:** seed, eval token, rules and tests, 8 MCP tools, smoke test green, README
  with token steps.
- **L2, complete:** sign-up/login/profile, REST API, Genie and UI (usable on a phone), evals,
  `ARCHITECTURE.md`.
- **L3, standing out,** only with a green smoke test, in this order:
  1. Bonus: voice and Hinglish. Web Speech API mic and optional spoken replies (en-IN, hi-IN),
     hidden if unsupported. Voice never places an order without a tap.
  2. One-click demo profiles and example prompts, including the brief's sentence and an
     allergy trap.
  3. Safety receipt in the cart preview.
  4. "Connect your assistant" page: MCP URL, the user's token, Inspector steps.
  5. Live order status over SSE.
  6. "Your usual": `view_cart` also returns recent orders.

## 9. Documents
- `README.md`: live link, token steps, MCP connection, eval table, assumptions, limitations
  (over MCP the server cannot verify that a human said yes), AI usage, 3-line submission summary.
- `ARCHITECTURE.md`, `DECISIONS.md`, `STATUS.md`, `BLOCKERS.md`, `EVALS.md`.
- `AI_USAGE.md`: what AI wrote and how it was tested. Leave "Checked by me" EMPTY for the owner.
- `WALKTHROUGH.md`, simple English with file:line references: 2-minute code tour; request path;
  why the confirmation ID lives in code; ask versus act; what broke and the fix; the eval
  failure; where AI helped, was checked, was not used; 10 likely questions with answers.

## Done only when verified
Smoke test passes against the live URL; UI works in a private window and on a phone; MCP
Inspector completes an order on the live URL; a clean clone installs, tests and runs evals;
eval numbers are real; no secrets committed. If something is not done, say so.
