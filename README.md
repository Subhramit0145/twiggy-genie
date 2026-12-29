# Twiggy Genie

A food-ordering assistant for six Indian cities. Ask for a dish, revise the cart and review the delivery estimate before spending. An external assistant can use the same eight tools over Streamable HTTP.

![Genie on desktop](desktop.png)

[Mobile screenshot](mobile.png) · [Compare meals](comparison.png) · [Architecture](ARCHITECTURE.md) · [Scorecard](SCORECARD.md) · [All 40 traces](results.json) · [MCP and concurrency audit](audit-results.json) · [Dataset notes](data/twiggy_genie_v1/README.md)

## Run locally

Tested with Python 3.14 on Windows. Run commands in the project root. No API key or separate database server is required.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app:app --port 8080
```

On Linux or macOS use `.venv/bin/python` in place of `.venv\Scripts\python`. Open [Genie](http://127.0.0.1:8080) or [health check](http://127.0.0.1:8080/healthz). Use requirements.txt for runtime only. Configuration is optional. See [.env.example](.env.example).

**Test login** — opening the app creates a private guest account with a vegetarian Bengaluru profile and a ₹1,000 limit. Select the city/avatar to edit it, create a password account or sign in. There is no public shared password. New accounts start with a separate cart. Sessions expire in 24 hours.

Try a conversation in the default profile.

1. “Spicy dosa”
2. “Make it two”
3. “Swap the dosa for something less spicy”
4. Check the price, spice and delivery breakdown. Answer “yes” and watch the chat for status changes.
5. Try “my usual” or share a fresh cart with a second browser. The host must review again after a guest addition.

## Remote MCP contract

Use a fresh bearer per evaluator. This endpoint deliberately permits creating an isolated account without a signup step.

```bash
curl -s http://127.0.0.1:8080/api/eval/token -H 'Content-Type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

```powershell
$profile = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$session = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8080/api/eval/token -ContentType application/json -Body $profile
$session.token
```

The JSON response has a single `token` field. Set a Streamable HTTP client's URL to `http://127.0.0.1:8080/mcp` and its `Authorization` header to `Bearer <token>`. Use the public HTTPS origin in place of localhost when hosted. The Python SDK integration in [client_check.py](client_check.py) is an executable client example. No trailing slash, cookies or user ID parameter required. The app checks browser origins against its own host. Use a native client or a proxy that supports a matching Origin.

| Tool | Main arguments and behavior |
| --- | --- |
| search_restaurants | query, city, cuisine, restaurant_id, diet, veg, allergens, max_price, min_rating, max_eta, min_spice, max_spice. Returns compatible dishes grouped under open kitchens |
| get_menu | restaurant_id such as R001. Profile-filtered menu with availability. Browsing a different city is possible, checkout remains local |
| add_to_cart | dish_id such as D0001, quantity, action (add, set, remove, clear), optional replace_dish_id, max_total, diet and allergens. Extra constraints persist until clear or order. Use an empty dish_id for clear |
| view_cart | No arguments. Line items, total, limit, kitchen and ETA |
| preview_order | Start with no arguments. Show the cart, address and total. Hold confirmation_id privately and ask for approval. If requires_second_confirmation is true, after the first yes call preview_order again with first_confirmation_id set to the initial ID. Show the amount again and wait for a second yes |
| place_order | Supply confirmation_id from the latest preview. Above ₹2,000 only the rotated second ID with confirm_high_value set to true works. Both steps share the original five-minute expiry |
| track_order | Optional order_id, defaults to the latest |
| cancel_order | order_id before PREPARING |

All tools advertise typed input and output schemas. Diet values are `veg`, `jain`, `eggetarian` and `nonveg`. Nonveg permits all diet types. Jain requires both veg and the Jain flag. Supported declared allergens include peanut, tree_nut, egg, dairy, shellfish, soy and gluten. Fish is additionally filtered by dish name. Unknown profile allergens are rejected. Menu metadata cannot rule out cross-contact.

**Commerce API** — POST the same arguments as JSON to `/api/tools/{tool_name}` with a bearer token. Use an empty object for no arguments. POST `/api/signup` with email, password and optional profile, POST `/api/login` with email and password, POST `/api/logout` to revoke. GET or PUT `/api/profile` reads or replaces the profile. GET `/api/orders` returns recent receipts. POST `/api/chat` with a text field streams trace and reply events. GET `/api/live` streams changes. POST or DELETE `/api/invite` creates or revokes a 30-minute guest link. POST `/api/group` with key and optional dish_id reads or adds one dish.

## Evidence against the rubric

| Area | Implemented and checked |
| --- | --- |
| Auth and model · 10 | Scrypt, expiring revocable opaque sessions, owner-scoped lookups, separate guest capabilities and receipts |
| Commerce · 15 | 120 restaurants, 3,000 dishes, filtering, coordinate ETA, five stages, cancellation, closed and cross-city rejection |
| MCP · 20 | Official FastMCP server and ClientSession handshake, eight schemas, invalid IDs, owner isolation, replay and high-value tests |
| Agent · 20 | Local deterministic language planner, numbered alternatives, edits, clarifications, confirmation, streamed replies and tool trace. Unfamiliar phrasing can fail |
| Guardrails · 15 | Hard profile budget, allergy and diet enforcement at write and placement, stripped descriptions, single-use approvals and race tests |
| Evals · 10 | All 40 supplied intents, black-box HTTP and structured event checks. Four strict misses detailed below |
| Engineering · 10 | Automated tests, Dockerfile, Compose, CI definition, architecture and setup. Hosting and remote uptime remain unverified |
| Bonus · up to 30 | Group ordering tested in two browser contexts, selected Hinglish phrases tested, time-of-day prompts in IST, browser voice input and read-aloud controls. Voice requires browser support and microphone permission and was not tested with real speech |

These are rubric weights. Official scoring and the private 15-task suite belong to the judges.

## Reproduce the checks

For a full run from the root, install requirements-dev.txt and run the following with the virtual environment active. The verifier starts an isolated loopback service with its own temporary database. It checks every previously passing intent against [the baseline](baseline.json), runs the official SDK client, tests the interface in Chromium and writes fresh evidence.

```bash
python -m playwright install chromium
python verify.py
```

For individual checks against an existing test server, run the following from another terminal. Set BASE_URL to test another origin. Use a fresh service for repeated benchmarks because anonymous account creation is rate limited. These checks create simulated users and orders.

```bash
python -m pytest -q
python client_check.py
python audit.py
python -m playwright install chromium
python browser_check.py
python evaluate.py
```

The browser check writes desktop.png, mobile.png and comparison.png. The intent runner creates a fresh profile per case, sends the original text, inspects cart and history, checks returned choices against the dataset and answers yes after a preview. It writes results.json. Genie never reads the evaluation intents or expected labels.

| Local metric | Result |
| --- | ---: |
| Automated tests | 100/100 |
| Independent MCP journeys | 15/15 |
| Policy comparisons | 3,072,000 matched |
| Strict task success | 36/40 (90%) |
| Measured constraint violations | 0/40 |
| Completed simulated orders | 17 |
| Mean tool calls per task, including confirmation | 3.475 |
| Mean first reply completion | 165.85 ms |
| Mean task latency including verification, excluding account creation | 204.75 ms |
| 95th percentile task latency | 272 ms |
| Model inference cost | $0 |

Timing includes paced streaming on localhost. Inference cost excludes compute and hosting. Successful clarification, refusal or safe alternatives count when expected. For intent 5 the test requires a budget stop and a second-approval warning. The actual two-yes flow is exercised separately with a funded cart. Intent 6 names a missing kitchen. The client check independently opens the poisoned R007 menu. The measured violations cover early placement, profile diet/allergens, closed or wrong-city results and cart spend. Exact dish, ETA and spice checks affect task success.

**Strict misses** — 15 and 29 ask for chicken biryani in Delhi and Pune. 20 and 34 ask for dessert in Mumbai and Hyderabad. Those cities lack the requested local menus. Three runs offered alternatives and one declined. None ordered a substitute. The benchmark keeps these as misses.

**What changed after a failed run** — the first evaluation accepted a Chicken Kathi Roll as a match for chicken biryani because the kitchen was named Biryani Express. The planner now checks food terms against dish and cuisine independently of the kitchen name. The regression test requires alternatives and an empty cart before selection. Another test separated the Hinglish budget “300 ke andar” from quantity.

## Deployment

[Live demo](https://twiggy-genie-09qb.onrender.com/) · [Health check](https://twiggy-genie-09qb.onrender.com/healthz)

Render Free can take about a minute to wake after inactivity. A gateway page before the first successful visit is served upstream. If that happens, wait for the health check to return JSON and refresh. Returning browsers can fall back to a cached copy of the public interface. The app retries temporary startup read failures for about 90 seconds and offers a manual retry. It never caches API responses or replays an order. If checkout was interrupted, check Orders before trying again. Free instances use temporary SQLite storage, so restart or spin-down can reset demo data.

Use `docker compose up --build -d` with the supplied volume, or deploy the Dockerfile as one always-on service with a writable persistent mount at /state. The image honors PORT. Terminate HTTPS at a proxy, preserve Host and Authorization, disable response buffering and allow long-lived SSE. Use /healthz for probes. Verify client_check.py against the resulting origin. The Docker build and hosted environment have not been exercised locally. No real payment or delivery is performed.

## AI usage and attribution

OpenAI Codex generated the implementation, original interface illustrations, tests, documentation and evaluation tooling from the supplied brief and dataset, ran the local checks and revised the planner after failures. No generative model runs during ordering. The dataset comes from the supplied India AI Open bundle. DM Sans is bundled under its [OFL licence](web/fonts/OFL.txt).
