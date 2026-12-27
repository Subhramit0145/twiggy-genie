# How Twiggy Genie works

```mermaid
flowchart TD
  UI[Browser and optional speech] -->|POST chat| Chat[Genie planner]
  UI -->|REST tools| API[FastAPI auth and schemas]
  Client[External MCP client] -->|Bearer /mcp| MCP[FastMCP Streamable HTTP]
  Chat --> Tools[Eight shared Python tools]
  API --> Tools
  MCP --> Tools
  Group[Invite holder] -->|Add only| Policy
  Tools --> Policy[Quote, diet, city, allergy, budget and confirmation checks]
  Policy --> Data[(Read-only JSON catalogue)]
  Policy --> DB[(SQLite)]
  DB --> Status[Time-based simulator]
  Status -->|SSE /api/live| UI
  Chat -->|SSE trace and words| UI
```

The diagram separates request paths. The same middleware authenticates protected REST, chat, live and MCP requests before a handler executes. The request context carries a server-resolved user ID. The browser never chooses an owner. The invitation route resolves its narrower capability separately.

## State and ownership

| Record | Keys and lifetime |
| --- | --- |
| users | Integer primary key, optional unique email, salted scrypt verifier, profile JSON, one cart map of dish ID to quantity, pending preview, planner state, invitation digest and expiry |
| sessions | SHA-256 digest of a random 256-bit bearer, user foreign key, 24-hour expiry |
| cart_limits | One row per active basket with extra diet, excluded allergens and total cap. Constraints intersect the profile and survive guest or direct edits until clear or placement |
| orders | Random order ID, user foreign key, immutable receipt JSON including address and prices, created time and cancellation bit. History index on owner and time |
| catalogue | Stable R and D IDs. Menu index built from the supplied JSON at startup. No network fetch. Descriptions are discarded before tools or planner can access them |

Each write uses parameterized SQL in a short transaction. SQLite BEGIN IMMEDIATE serializes preview consumption with cart changes. Failed mutations roll back. Cart snapshots keep a small basket together. Historical receipts survive catalogue and address changes. A production migration would split line items for reporting and use row locks in Postgres.

## The approval boundary

1. A cart edit checks every current dish, quantity, diet and declared allergen, restaurant, city and total. Swaps are a single write. Mutation destroys the previous pending approval and planner state.
2. Preview rebuilds the quote and saves the digest of a random capability, the profile, cart, quote and an expiry five minutes ahead. A newer preview supersedes the old one. Genie retains its own capability in private conversation state so the browser can reply with plain text. Treat the database as sensitive.
3. Genie accepts a standalone affirmative only while waiting. The web client returns the opaque revision it received with its last preview or choice list. A stale tab cannot use its revision to approve a different basket. A total over ₹2,000 requires another call to preview_order with the first confirmation ID. This rotates the ID without extending the deadline. The first ID cannot authorize placement even if a caller sets the high-value flag. A second yes allows Genie to send both the new ID and the flag. External assistants must collect genuine consent. A server can verify protocol steps but cannot observe the human conversation in another client.
4. Placement checks owner, token, time, exact snapshot, live availability and price. The order insert, consumption, cart reset and invitation revocation commit together. Concurrent replay can create at most one order. If a response is lost, use track_order before trying again.

## Decision rules

For comparisons Genie keeps its top-ranked candidate, then considers the cheapest and fastest eligible dishes and fills any duplicate slots from the ranking. Labels are computed over the full filtered set. Each card references a server-side selection, so a display label or client-supplied price never sets the charge.

The planner reads structured menu vocabulary and parses English plus selected Hinglish expressions. It combines user restrictions with request filters, divides the remaining allowance by quantity and ranks eligible dishes using dish rating + 0.35 × restaurant rating − 0.009 × ETA. Fastest and cheapest requests use their respective sort keys. An ambiguous prompt gets one question. A specific satisfiable request gets a reversible cart edit and preview. Missing dishes can yield numbered alternatives. A different dish requires an explicit selection. The menu does not establish cross-contact safety, nutrient content or medical suitability.

Coordinates default to the profile city centre when both optional fields are absent. Travel is the ceiling of three minutes per kilometre of great-circle distance. Kitchen prep runs concurrently, so an order uses the longest prep plus one trip. No delivery fees, taxes or real payments. The simulator derives the stage at read time, one step every STEP_SECONDS, and freezes cancellation before preparation. A live stream checks for changes every two seconds, including changes made by other clients.

## Deployment limits

Use one Uvicorn worker with a persistent local filesystem. Chat sequencing and IP throttling are process-local. Multiple devices on the same account share a single conversation and pending approval. SSE emits completed tool records and a paced word stream. This design keeps the same registered tool functions in process for Genie and uses the official SDK for remote clients. It avoids provider outages, API costs and sending addresses to a model. It has a smaller language range than an open-ended LLM.

For public use configure HTTPS and host validation at the reverse proxy, forward the original Host, disable stream buffering and restrict trusted forwarding headers. The app checks browser Origin against Host and uses bearer auth. The SDK's localhost-only host filter is disabled to allow remote hosts. Browser tokens are stored in localStorage. Keep scripts same-origin. The share secret stays in the URL fragment and the request body. Anyone with it can see the cart, budget and eligible menu, but cannot see the address, place, remove or cancel. Host restrictions apply to everyone. Rotate or revoke the link as needed.

Before operating beyond a demo, add automatic expired guest/session cleanup, managed backups, stronger distributed rate limiting, secure session cookies for the web UI, email verification, and audited deletion and retention controls. Speech input may use the browser vendor's recognition service.
