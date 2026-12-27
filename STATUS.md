# Build status

## L0 — skeleton and deployment foundation

- Added a FastAPI service with `GET /healthz`.
- Added pinned runtime dependencies, a Cloud Run compatible Dockerfile, and `.env.example`.
- Dataset README inspected: 120 restaurants, 3,000 dishes, and 40 intents; no dataset behavior is implemented in L0.

## Verification

- `py -m pip install -r requirements.txt` — passed; both pinned direct dependencies installed.
- `py -m uvicorn main:app --host 127.0.0.1 --port 8080` and `Invoke-RestMethod http://127.0.0.1:8080/healthz` — passed; returned `{"status":"ok"}` with HTTP 200.
- `docker build -t twiggy-genie:l0 .` — not verified; Docker Desktop's Linux engine is unavailable (`dockerDesktopLinuxEngine` pipe missing).
- `FastAPI TestClient` check — unavailable because `httpx` is not part of the pinned runtime dependencies; the live local HTTP check above verified the route.

## Deployment

- No deployment attempted in this milestone.

## L1 — data, commerce, and MCP

- Seeded the supplied 120 restaurants and 3,000 dishes; added evaluation tokens, hashed credentials, profile endpoints, service-level diet/allergen/price/open checks, cart/order APIs, and all eight MCP v2 tools.
- Read the dataset README and checked all 40 intent records, the diet/allergen values, open flags, hours, coordinates, prep times, and injected descriptions. See `DECISIONS.md`.
- `py -m pip install -r requirements.txt` — passed with pinned FastAPI, MCP 2.4.1, SQLAlchemy, argon2, Gemini SDK, and PostgreSQL driver.
- `py -m compileall -q .` — passed.
- `py seed.py` — passed; reports 120 restaurants, 3,000 dishes, six injected description rows.
- `py scripts/smoke.py --base-url http://127.0.0.1:8080` — passed: eight tools, required-arguments-only order, track, cancel, tool error, unauthenticated REST rejection, allergy alias, hard cap, and two-step default budget acknowledgement.
- `GET /healthz` — passed in L0 and retained.
- Docker build — not verified because Docker Desktop's Linux engine is unavailable.
- Live deployment — not attempted; no cloud account credentials are configured.

## L2 — accounts, Genie, UI, and eval harness

- Added Argon2 signup/login, profile editing, REST commerce routes, stored conversations, streamed chat/tool trace, and responsive same-origin UI.
- At the time of L2, Gemini received MCP tool schemas and called only through the authenticated real MCP client. `place_order` was hidden from the model; host code checks the preview, cart digest, and explicit confirmation.
- `py scripts/test_agent.py` — passed using a stub provider response and the real local MCP endpoint; verified tool selection, hidden confirmation ID, and separate host-side confirmation.
- Signup, login, profile read, static asset, and no-key chat SSE — passed locally. Chat reports when the Groq key is missing.
- `py evals/run.py --base-url http://127.0.0.1:8080 --results evals/l2-no-key-results-v2.jsonl` — 40 intents sent, 0 model intents evaluated because the provider key is absent; no model success rate claimed. Details in `EVALS.md`.
- `py scripts/smoke.py --base-url http://127.0.0.1:8080` and `py -m compileall -q .` — passed after L2 changes.
- Real provider behavior, generated model quality, live deployment, and mobile browser checks remain unverified.

## L3 — voice, safety receipt, and live status

- Added optional en-IN/hi-IN browser voice input and spoken replies. Voice recognition fills the composer and does not submit; the user still taps Send.
- Added demo prompts including the brief request and peanut-allergy trap, safety checks in every order preview, assistant connection details, three recent orders in the cart, and authenticated order-status SSE.
- `py scripts/smoke.py --base-url http://127.0.0.1:8080` — passed after L3 service changes, including receipt checks and recent order output.
- `py scripts/test_agent.py` — passed, including live local status SSE and host-side confirmation.
- `py -m compileall -q .` — passed after L3 source changes.
- `node --check static/app.js` — passed. `GET /`, `/static/app.js`, `/static/style.css`, and `/static/l3.css` — all HTTP 200.
- Expanded `py scripts/smoke.py` — passed: allergen alias and untracked allergy block, veg/meat, injection exclusion, closed restaurants, hard cap receipt, stale confirmation, wrong-user order, external Host 401, required-only order, reused ID, and five parallel placements creating one order.
- Visual browser inspection — blocked: browser automation could not attach/capture its IAB tab or selected Chrome window. No visual or real microphone claim is made.
- Browser visual inspection, real browser microphone/speech support, Docker build, Groq, and deployed service remain to verify.
- Final setup review: added `.env` loading before application configuration imports so the README's local setup steps actually apply the documented values.

## Groq provider update

- Chat now uses Groq only, with the OpenAI-compatible chat completions endpoint and MCP tool calling. Local Groq settings load from the ignored `.env/api_key.md` file; the key is never logged.
- `scripts/test_agent.py` now stubs Groq HTTP responses and verifies tool use, hidden confirmation IDs, and host-side confirmation without calling the provider.
- `py -m compileall -q .`, `node --check static/app.js`, `git diff --check`, `py scripts/test_agent.py`, and the full `py scripts/smoke.py --base-url http://127.0.0.1:8080` passed.
- Initial integration tests used a mock provider to avoid accidental API usage; the real 40-intent run below was performed after the user authorized it.
- Regression investigation: dataset has zero paneer biryani dishes attached to Pune restaurants. Search correctly returns no match; evaluator now respects this data-backed unavailability. Targeted generic ten-item budget and confirmation regressions passed.
- The latest full Groq run attempted all 40 intents, but HTTP 429 exhausted bounded retries for 36; 4/4 evaluated intents passed. This is not a 40-intent pass rate. Details and latency/tool metrics are in `EVALS.md`.
