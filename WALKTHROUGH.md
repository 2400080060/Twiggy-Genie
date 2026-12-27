# Two-minute walkthrough

## Request path

The browser calls the one FastAPI service. Signup or login returns a random token; the database stores only its hash. REST and `/mcp` check the token and find the matching user. Restaurants and dishes were seeded from the provided data.

When someone chats, `agent.py` asks Gemini which MCP tool it needs. The agent connects to this app's `/mcp` endpoint with that user's token. It doesn't call the database service directly. Tool results and activity are streamed back to the browser. The service checks diet, allergies, availability, quantities, and prices.

## Why confirmation lives in server code

The server creates a random confirmation ID after preview. It stores only a hash, along with the user, cart fingerprint, total, and five-minute expiry. The ID is single-use. Genie keeps it out of the model output and only calls `place_order` after a clear yes and a matching cart. This means a model cannot turn an ordinary request into an order. An MCP client can still call placement after a valid preview because the server cannot hear or verify a human's spoken consent.

## Ask or act

Genie should ask one question when a missing choice changes the actual order and neither the profile nor the earlier conversation answers it. Otherwise it should use a clear assumption. Example: “something nice” needs a cuisine or meal choice; “vegetarian noodles under ₹300” gives enough to search.

## What broke and how it was fixed

MCP SDK 2.4.1 needs newer Starlette than the first L0 FastAPI pin allowed on this Python runtime. I checked the installed SDK metadata and updated the FastAPI pin to 0.168.5, which supports Starlette 1.11.2. The real MCP client then passed the order smoke flow.

The first eval harness treated a missing Gemini key as success when no cart violation happened. It now classifies every such intent as provider unavailable, so it cannot claim an unevaluated model pass.

## Where AI helped

Codex produced the application and tests. The Gemini loop was checked with a stub model response against a real local MCP client; the real Gemini API was not checked because this workspace has no key. `STATUS.md` lists the commands that ran. The “Checked by me” section in `AI_USAGE.md` is intentionally empty for the owner.

## Likely questions

1. **Why MCP?** It gives an assistant a standard, authenticated interface to the same commerce rules as the REST app.
2. **Where are the rules?** `service.py`; routes and MCP tools call it.
3. **Where is the user ID read?** From the bearer token on each API/MCP request.
4. **How are passwords stored?** As Argon2 hashes; plaintext passwords are not saved.
5. **How are allergens handled?** Profile and conversation exclusions are combined, aliases are normalized, and unknown data is blocked when an allergy exists.
6. **How is ETA estimated?** Prep minutes plus haversine travel time at 20 km/h from a city-centre coordinate proxy.
7. **Why not let Gemini call place_order?** Host code has to see a current preview, an unchanged cart, and a clear yes first.
8. **How does the status advance?** It is derived from elapsed time in 45-second steps, so no background timer is required.
9. **What did evaluation show?** No model score: 40 requests reached the no-key fallback, so zero intents were evaluated.
10. **What remains?** Configure Gemini, build and deploy the container, connect a live database, and run the full model eval against the deployed URL.
