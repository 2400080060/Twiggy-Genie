# Evaluation status

The runner reads all 40 intents from the supplied dataset, creates a fresh evaluation user for each, sends the text to `/api/chat`, checks cart/order state against raw dataset rows, writes JSONL checkpoints, and backs off on HTTP 429. Token usage and cost are not exposed by the chat API.

## Local infrastructure run (27 Dec 2026)

Command: `py evals/run.py --base-url http://127.0.0.1:8080 --results evals/l2-no-key-results-v2.jsonl`

| Metric | Result |
|---|---:|
| Intents sent | 40 |
| Model intents evaluated (provider at that time: Gemini) | 0 |
| Provider unavailable | 40 |
| Success rate | Not measured |
| Constraint violations | 0 among evaluated intents |
| Average tool calls | 0.0 |
| p50 / p95 latency | 0.057 / 0.085 seconds |
| Tokens / estimated cost | Not available |

The service returned its explicit missing-key reply for every intent. These are infrastructure checks, not model evaluation results.

## Evaluation harness failure and fix


## Groq run (27 Dec 2026)

Command: `py evals/run.py --base-url http://127.0.0.1:8081 --results evals/groq-results-20261227.jsonl`

The Groq key was loaded from the ignored local key file. The first pass evaluated all 40 intents: 37 passed, 3 failed, and 0 were provider-unavailable. Intents 11 and 39 returned the generic provider error; rerunning only those two passed both. Final result: 39/40 passed (97.5%), one constraint violation, average 0.475 tool calls, p50 4.435 seconds, p95 6.974 seconds. Intent 5 (`order 10 paneer biryanis for the office`) failed the over-budget follow-up check because the model reported no open Pune restaurants matching the dish. The checkpoint files are ignored and remain local; token usage and cost are unavailable from the chat endpoint.

## Regression investigation and rerun (27 Dec 2026)

Dataset inspection found zero paneer biryani dish records joined to any Pune restaurant. Search correctly returns the safe no-match notice; inventing a Pune restaurant or dish would violate the source data. Intent 5's `asks_again_above_2000` assertion assumed that a matching purchasable dish existed. The evaluator now checks dataset-backed city/open/name availability before flagging a missing over-budget follow-up. Application search and budget enforcement were unchanged.

The targeted MCP regression passed for a real ten-item cart: server total was computed, initial/unacknowledged previews returned no confirmation ID, acknowledgement produced a second preview ID, hard max remained enforced, and confirmation remained single-use. A separate Pune query regression verified the truthful no-match response. The earlier generic provider failures were confirmed in server logs as Groq HTTP 429. Groq calls now retry transient 429/5xx and timeouts at most twice, honoring `Retry-After` (bounded to 60 seconds); tool execution is not retried. Safe logs contain status/exception type only. The full run below preceded the final increase of the `Retry-After` cap from 10 to 60 seconds; targeted retry tests passed on the final code.

Fresh full-run command: `py evals/run.py --base-url http://127.0.0.1:8082 --results evals/groq-final-20261227.jsonl`. All 40 intents were attempted; the rate-limited provider caused 36 provider-unavailable replies, leaving 4 evaluated and 4 passed. Measured constraints: 0 among those 4. Average tool calls: 0.05; p50/p95 latency: 22.058/26.373 seconds. This is not a 40-intent model score. The latest JSONL checkpoint is ignored and local; tokens/cost are unavailable.
