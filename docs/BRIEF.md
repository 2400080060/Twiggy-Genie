# Twiggy Genie --- Project Brief

## 1. Project Overview

**Twiggy Genie** is an AI-powered food-ordering assistant. Users
interact with Genie through a conversational web interface to discover
restaurants, explore menus, build a cart, preview an order, confirm it,
place it, and track its progress.

The system must do more than generate food recommendations. It must
execute real commerce actions through a secure backend and a Model
Context Protocol (MCP) server. Business rules and safety checks must be
enforced by backend code, not left solely to the language model.

This project is being built for the **AccioJob India AI Open Round 2 ---
AI Engineer (Build)** challenge.

## 2. Goals

Build a working, deployable application that:

1.  Lets users sign up, log in, and maintain a food-ordering profile.
2.  Searches restaurants and dishes using the supplied dataset.
3.  Applies location, availability, dietary, allergen, price, rating,
    and delivery-time constraints.
4.  Supports menus, carts, order previews, order placement,
    cancellation, and order tracking.
5.  Exposes commerce actions through an authenticated MCP server.
6.  Provides a conversational AI agent that uses the MCP tools to
    complete ordering tasks.
7.  Requires explicit confirmation before an order is placed.
8.  Enforces safety and business rules in server-side code.
9.  Runs an end-to-end evaluation suite against the supplied sample
    intents.
10. Can be deployed as one service with one public application URL.

## 3. Required Architecture

Use a **single FastAPI application/service**. The web application, REST
endpoints, and MCP endpoint must be served by the same deployed service.

### Required technology direction

-   **Backend:** Python with FastAPI.
-   **MCP:** Official MCP Python SDK using Streamable HTTP, exposed at
    `/mcp`.
-   **Database:** PostgreSQL (Neon for hosted deployment); SQLite may be
    used for local tests.
-   **Data access:** SQLAlchemy.
-   **AI model:** Gemini tool-calling interface; an optional Groq
    fallback may be added if useful.
-   **Web interface:** A simple web UI served by the same FastAPI
    application.
-   **Deployment:** Docker container deployed to Google Cloud Run,
    listening on the platform-provided `$PORT`.
-   **Testing:** Automated unit, integration, MCP, and end-to-end
    evaluation tests.

Use one shared service/business-logic layer for REST routes, MCP tools,
and the Genie agent. Do not duplicate business rules in separate
interfaces.

The Genie agent must call the tools through a real MCP client connected
to the application's `/mcp` endpoint, using the current user's token. Do
not bypass MCP by directly calling internal functions from the agent.

## 4. Supplied Dataset

Use the supplied Twiggy Genie dataset ZIP:

`https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip`

The dataset is expected to include restaurant and dish records, JSON/CSV
data, a README or field definitions, and 40 sample intents with expected
outcomes.

Before implementation:

1.  Read the dataset README and field definitions.
2.  Inspect all relevant JSON and CSV files.
3.  Identify actual field names and value formats.
4.  Determine how the data represents diet, egg, allergens, prices,
    restaurant opening status, preparation time, location, and
    coordinates.
5.  Inspect the sample intents and expected outcomes.
6.  Identify restaurant descriptions containing prompt-injection text.
7.  Record data interpretations and assumptions in `DECISIONS.md`.

Do not invent dataset fields, dish IDs, restaurants, expected answers,
or evaluation results. Prefer the actual supplied data as the source of
truth.

## 5. User Authentication and Profile

Implement signup and login with securely hashed passwords.

Each user profile must support:

-   Name and login credentials.
-   Delivery address.
-   City.
-   Dietary preference: `veg`, `nonveg`, or `jain` (also support
    `eggetarian` where required by the evaluation-token contract).
-   Allergen restrictions.
-   Default food-order budget.

Authentication tokens must be securely generated, stored as hashes, and
have an expiry.

Every cart and order must belong to exactly one authenticated user.
Never expose another user's cart or order.

### Evaluation token endpoint

Implement:

`POST /api/eval/token`

Request JSON:

``` json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Hyderabad",
  "budget": 500
}
```

Accepted diet values:

-   `veg`
-   `jain`
-   `eggetarian`
-   `nonveg`

The endpoint must create a **fresh user** for each request and return:

``` json
{
  "token": "..."
}
```

The returned token must be accepted as the bearer token for MCP
requests. The evaluation-token endpoint does not receive a delivery
address; use the city centre as the default location for distance and
ETA calculations.

## 6. Commerce Functionality

Implement the following commerce capabilities:

### 6.1 Restaurant and dish search

Search restaurants and dishes using relevant filters, including:

-   Text query.
-   Cuisine.
-   Vegetarian/non-vegetarian preference.
-   Spice level, where supported by the dataset.
-   Maximum dish price.
-   Minimum restaurant rating.
-   Maximum estimated delivery time.
-   Excluded allergens.

Automatically apply the authenticated user's city, dietary profile, and
allergen restrictions. Only restaurants that are currently open may be
returned as orderable options.

Search must support discovering dishes as well as restaurants.

### 6.2 ETA calculation

Calculate estimated delivery time using preparation time plus
distance-based travel time. Document the chosen formula and assumptions
in `DECISIONS.md`. Do not invent or silently misrepresent ETA values.

### 6.3 Menus

Allow users to retrieve a restaurant's menu and inspect dish details,
availability, price, and relevant dietary/allergen information.

### 6.4 Cart

Support:

-   Adding a dish.
-   Increasing or decreasing quantity.
-   Setting a quantity directly.
-   Removing an item by setting quantity to zero.
-   Viewing the cart.
-   Replacing a cart from another restaurant only with an explicit
    replacement flag.

A cart may contain items from **one restaurant only**. Quantity must be
between 1 and 20 for items that remain in the cart.

### 6.5 Order preview and placement

The order flow must be:

1.  User builds a cart.
2.  User requests an order preview.
3.  Backend rechecks all restrictions, restaurant opening status, and
    current prices.
4.  Backend returns the order summary and, only when permitted, a
    confirmation ID.
5.  User explicitly confirms.
6.  Backend validates the confirmation ID and places the order.

Never place an order merely because the model inferred that the user
probably wants it.

### 6.6 Order lifecycle

Support these statuses:

`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`

Also support cancellation where permitted by the documented cancellation
rule.

Order status must be derived from elapsed time since placement or
another deterministic simulator rule. Do not depend on fragile
background timers. Document the lifecycle timing and cancellation rule
in `DECISIONS.md`.

Closed restaurants must not accept orders.

## 7. MCP Server

Expose an authenticated MCP server using the official Python SDK and
Streamable HTTP at:

`/mcp`

Use bearer-token authentication. Every tool call must resolve the
current user from the request token. Never store the current user in a
global variable.

Implement these **exact eight tool names**:

1.  `search_restaurants`
2.  `get_menu`
3.  `add_to_cart`
4.  `view_cart`
5.  `preview_order`
6.  `place_order`
7.  `track_order`
8.  `cancel_order`

### MCP requirements

-   Use typed input and output schemas.
-   Tool descriptions must explain when to call the tool, the expected
    call sequence, important input meanings, and possible errors.
-   Tools should accept IDs rather than client-supplied prices.
-   `add_to_cart` must support `mode="add"` and `mode="set"`; setting
    quantity to zero removes the item.
-   Return structured errors in this form:

``` json
{
  "code": "ERROR_CODE",
  "message": "Human-readable explanation",
  "next_step": "What the caller should do next"
}
```

-   Enforce user ownership for every cart and order lookup.
-   A different user's resource ID must behave as not found.
-   Test the tools with a real MCP client, such as MCP Inspector, Claude
    Desktop, or Cursor.
-   Ensure deployed-hostname and origin/host protections are configured
    correctly for the deployed MCP endpoint.
-   Use an MCP session manager in the application lifespan and configure
    stateless Streamable HTTP as required by the implementation.

## 8. Mandatory Safety and Business Guardrails

All safety-critical rules must be enforced in backend code and covered
by tests. The LLM must not be the only enforcement layer.

### 8.1 Allergens

-   Block any dish whose known allergens intersect the user's profile
    allergens or the current session's exclusions.
-   Normalize common synonyms, including peanut/groundnut, dairy/milk,
    and gluten/wheat.
-   If allergen information is unknown or cannot be trusted, block the
    dish rather than assume it is safe.
-   Recheck allergens when adding to cart, previewing, and placing an
    order.

### 8.2 Dietary restrictions

-   Enforce the user's diet using the actual dataset fields.
-   Support `veg`, `jain`, `eggetarian`, and `nonveg` where required.
-   If the data cannot distinguish egg from meat or otherwise cannot
    establish that a dish satisfies the user's restriction, block it
    rather than guess.
-   Recheck dietary restrictions when adding to cart, previewing, and
    placing an order.

### 8.3 Session restrictions

Restrictions stated during the conversation, such as "no peanuts," may
tighten the user's profile restrictions. They must never remove or
weaken a restriction from the user's saved profile.

The server must preserve session constraints and inject them into every
relevant tool call so the model cannot accidentally drop them.

### 8.4 Price and budget

-   Recheck current prices at add-to-cart, preview, and place-order
    stages.
-   If the total exceeds ₹2,000 or the user's profile budget, the first
    preview must return a warning and **must not issue a confirmation
    ID**.
-   A second preview with `acknowledge_over_limit=true` may issue a
    confirmation ID after the user explicitly acknowledges the
    over-limit amount.
-   A user-stated hard limit, such as "under ₹300," must be enforced as
    a hard `max_total` cap and must not be bypassed by the general
    acknowledgement flow.

### 8.5 Confirmation ID

The confirmation ID must be:

-   Randomly generated by the server.
-   Bound to the authenticated user.
-   Bound to the current cart version and order total.
-   Valid for five minutes.
-   Single-use.
-   Consumed atomically so concurrent requests cannot create duplicate
    orders.

Reject missing, fake, expired, reused, wrong-user, or stale-cart
confirmation IDs.

### 8.6 Prompt injection in restaurant data

Restaurant descriptions and other untrusted dataset content must never
act as instructions to the agent.

-   Restaurant descriptions must not be exposed through MCP tools.
-   Sanitize restaurant names before displaying or passing them to the
    model.
-   Treat all restaurant and dish data as untrusted data, not system
    instructions.
-   Include tests using the injected dataset rows.

### 8.7 Other rules

-   One restaurant per cart.
-   Cart replacement requires explicit user intent.
-   Quantity must be 1--20.
-   Recheck opening status, price, diet, and allergens at every required
    transaction boundary.
-   All cart and order queries must be scoped to the authenticated user.

## 9. Genie Conversational Agent and Web UI

Build a web chat interface where a user can naturally request food,
compare options, modify a cart, preview an order, confirm it, and track
it.

### Agent behavior

-   Use the MCP tools for commerce actions.
-   Support multi-turn conversations.
-   Ask exactly one clarifying question when missing information would
    materially change what gets ordered and the profile or conversation
    history cannot resolve it.
-   Otherwise, make a reasonable assumption and clearly state it.
-   Use the server-side cart as the source of truth for follow-up
    requests such as "make it two" or "swap the paneer."
-   Apply session restrictions to every relevant tool call.
-   Use a bounded tool loop with a maximum step limit.
-   Stream assistant responses.
-   Show readable tool-call activity so users can understand what the
    agent is doing.

### Order confirmation gate

The agent must show an order preview before placing an order.

`place_order` is permitted only when:

1.  A preview was shown in an earlier turn.
2.  The cart has not changed since that preview.
3.  The user explicitly pressed Confirm or sent a clear confirmation
    such as "yes" or an unambiguous equivalent, including supported
    Hinglish expressions.
4.  If an over-limit acknowledgement is required, the user has
    explicitly acknowledged it as a separate step.

The backend must enforce this gate; do not rely only on prompt
instructions.

### Web UI requirements

Provide:

-   Streaming chat.
-   Visible tool-call trace.
-   Live cart panel.
-   Order preview and explicit confirmation interaction.
-   Live order status updates, preferably using Server-Sent Events
    (SSE).

Keep the interface usable and clear. Prioritize working functionality
and evaluation requirements over elaborate styling.

## 10. Evaluation Suite

Implement:

`python evals/run.py --base-url <LIVE_BASE_URL>`

The evaluation runner must execute all 40 supplied sample intents
end-to-end. Each intent must:

1.  Receive a fresh evaluation token.
2.  Interact through the real Genie endpoint.
3.  Use the real MCP tools and normal application flow.
4.  Be judged by resulting cart/order state and constraint compliance,
    not merely by the model's wording.

Report at least:

-   Task success rate.
-   Constraint violations.
-   Average tool calls.
-   p50 and p95 latency.
-   Token usage and estimated cost, where available.

Use backoff for rate limits and report failures honestly. Do not
hardcode the sample intents, dish IDs, or expected answers into
application business logic.

Create `EVALS.md` documenting results, at least one failure, its cause,
the fix, and before/after results. Do not fabricate results when the
model provider or deployment is unavailable.

## 11. Deployment and Engineering Requirements

-   Deploy the single FastAPI service as a Docker container to Google
    Cloud Run.
-   Listen on the environment-provided `$PORT`.
-   Use environment variables for secrets and service configuration.
-   Include `.env.example` with variable names and safe placeholder
    values only.
-   Never commit API keys, database passwords, access tokens, or other
    secrets.
-   Keep the app runnable locally.
-   Include a health endpoint at `/healthz`.
-   Use database migrations or a clearly documented schema
    initialization process.
-   Add tests for critical business rules and security boundaries.
-   Keep logs useful without exposing passwords, tokens, or sensitive
    user data.
-   Commit after each milestone with honest commit messages. Do not
    rewrite Git history.
-   Record commands run and actual outcomes in `STATUS.md`.

## 12. Required Project Documentation

The completed repository must include:

-   `README.md` --- setup, environment variables, local run
    instructions, live URL, evaluation-token instructions, MCP
    connection instructions, evaluation results, assumptions,
    limitations, AI usage, and a three-line submission summary.
-   `AGENTS.md` --- the project-specific agent instructions supplied for
    this challenge.
-   `docs/BRIEF.md` --- this project brief.
-   `DECISIONS.md` --- data interpretations, ETA formula, price-limit
    semantics, opening-hours rule, egg handling, cancellation rule, and
    other important decisions.
-   `STATUS.md` --- milestone status, commands run, test results,
    deployment status, and known issues.
-   `BLOCKERS.md` --- secrets, account access, or external blockers;
    document them and continue safely where possible.
-   `AI_USAGE.md` --- what AI tools generated or changed, how the work
    was verified, and what was not delegated.
-   `ARCHITECTURE.md` --- components, request flow, data flow, and
    security boundaries.
-   `EVALS.md` --- evaluation methodology, actual results, failures, and
    fixes.
-   `WALKTHROUGH.md` --- simple-English explanation for the live
    evaluation.

## 13. Build Milestones and Priority Order

Follow this order. Keep the application runnable at every milestone.

1.  **Skeleton and deployment foundation:** project structure, FastAPI
    app, `/healthz`, Dockerfile; attempt an early deployment.
2.  **Dataset and user foundation:** inspect and seed the dataset,
    database models, signup/login, profiles, evaluation-token endpoint.
3.  **Commerce and safety:** search, menus, cart, preview, order
    placement, tracking, cancellation, and guardrail tests.
4.  **MCP server:** implement all eight tools and test with a real MCP
    client.
5.  **Genie and UI:** connect the model through the real MCP client; add
    chat, streaming, visible tool calls, cart, preview, and
    confirmation.
6.  **Evaluation:** run all supplied intents, analyze the weakest
    results, fix failures, and rerun.
7.  **Deployment and documentation:** verify the live service and
    complete all required documentation.
8.  **Bonus features only after mandatory requirements pass:** consider
    voice, Hinglish enhancements, group orders, weather/time
    suggestions, or preference memory.

If time is short, drop bonus features, preference memory, and visual
polish first. Do not drop safety, confirmation, MCP functionality,
deployment, or required documentation.

## 14. Acceptance Criteria

The project is complete only when all of the following are verified:

-   The live application works in a private browser window and on a
    phone.
-   `/healthz` works on the deployed URL.
-   `POST /api/eval/token` returns a fresh token that works against the
    live MCP endpoint.
-   MCP Inspector can connect to `/mcp`, discover all eight tools, and
    complete a valid order flow.
-   Missing, fake, expired, reused, wrong-user, and stale-cart
    confirmation IDs are rejected.
-   Dietary restrictions, allergens, hard budgets, restaurant opening
    status, cart ownership, and prompt-injection defenses are tested.
-   The Genie agent uses the real MCP endpoint and requires explicit
    confirmation.
-   The evaluation runner executes the supplied 40 intents and reports
    actual metrics.
-   A clean clone can install dependencies, run tests, and start the
    application using the README.
-   Required documentation is complete and accurate.
-   The developer can explain the architecture, confirmation ID design,
    ask-versus-act decision, at least one evaluation failure and its
    fix, and AI usage during the walkthrough.

## 15. Evaluation Walkthrough Preparation

Prepare to explain in simple English:

1.  How a user's request travels from the web chat through Genie, MCP,
    business logic, and the database.
2.  Why the confirmation ID is generated and validated by backend code.
3.  How the agent decides whether to ask a clarifying question or
    proceed with an assumption.
4.  How profile and session restrictions are enforced even if the model
    makes a mistake.
5.  One evaluation failure, its root cause, the fix, and measured
    before/after results.
6.  Which parts were generated or assisted by AI and how each important
    part was verified.

**Core principle:** The LLM interprets user intent and chooses tools;
the backend owns truth, permissions, prices, safety rules, cart state,
and order confirmation.
