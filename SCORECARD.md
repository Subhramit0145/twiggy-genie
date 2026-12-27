# Twiggy Genie evaluation

**Estimated core score of 90/100.** This is a local engineering review against the published weights. The organizers control the hidden tasks, live checks, bonus allocation and interview. The score is capped at 100. Ten bonus points would close the estimated gap. No bonus points are assumed here.

| Area | Estimate | Evidence and remaining risk |
| --- | ---: | --- |
| Auth and data model | 9/10 | Expiring bearer tokens, scrypt, owner-scoped state, session revocation and restricted group links. Browser tokens remain in local storage. |
| Commerce | 14/15 | Catalogue, availability, filter intersections, distance ETA, atomic swaps, order history, cancellation and all five stages verified. Coordinates default to the city centre without geocoding. |
| MCP | 19/20 | Eight typed SDK tools and 15 concurrent client journeys. Single-use confirmation IDs rotate for high totals. Only the local HTTP deployment has been exercised. |
| Agent | 16/20 | Multi-turn quantity and spice changes, comparison cards, preference memory, visible calls, streaming, bounded affirmative responses. Rule-based language coverage still limits unfamiliar phrasing. |
| Guardrails | 14/15 | Checked full diet/allergen matrix, real injected menus, stale approvals, request-specific limits and races. External clients must obtain actual human consent. |
| Evaluation | 10/10 | All 40 samples, individual traces, inference cost, latency, documented misses and baseline comparison. |
| Engineering | 8/10 | Reproducible isolated verifier, browser checks, architecture, CI definition, deployment files. No public uptime, CI run or Docker build verified. |

## Before and after

| Measure | Baseline | Final local run |
| --- | ---: | ---: |
| Original regression tests | 40/40 | 40/40 |
| First 50 added edge cases | 23/50 | 50/50 |
| Additional boundary, privacy and basket tests | Unmeasured | 10/10 |
| Supplied sample intents | 36/40 | 36/40 |
| Measured sample constraint violations | 0 | 0 |
| Confirmed simulated orders from samples | 17 | 17 |
| Mean tool calls per sample | 3.475 | 3.475 |
| Mean first reply completion | 402.6 ms | 165.85 ms |
| Mean total per sample | 480.6 ms | 204.75 ms |
| Model inference spend | $0 | $0 |

The final run retains every previously passing sample ID. The mean elapsed time fell by about 57%. Grouping streamed words into small chunks accounts for much of that difference. These are individual local runs, not a throughput guarantee. The 95th percentile was 272 ms across 40 requests including follow-up verification. The final evaluator additionally checks line totals, alternatives against spend limits and missing local menus.

The 40 samples contain repeated prompts across cities. The first turns produced 17 previews, 14 option lists, six clarifying questions, two refusals and one budget stop. All 17 previews became exactly one receipt each after approval. IDs 15 and 29 lack local chicken biryani, and 20 and 34 lack open dessert kitchens. The evaluator checks those gaps against the original data. They remain strict misses.

## Independent checks

- **15/15 concurrent MCP journeys** used the official Python client, separate tokens, all six cities and all four diets. They verified compatible menus, independently calculated ETA, exact totals, approval flow, ownership and replay rejection. The eight injected restaurant descriptions were included. These are locally designed journeys, separate from the organizers’ hidden tasks.
- **3,072,000 policy comparisons** covered 3,000 dishes × four diets × 256 subsets of the seven declared allergen categories plus fish. A second implementation checked the policy function. This is a predicate test, not three million HTTP calls or proof of real ingredient safety.
- **Concurrency** preserved all 24 simultaneous additions. Of 24 simultaneous placement requests against one valid high-value approval, one succeeded and the other 23 were rejected.
- **Chromium** exercised comparison, mobile checkout, an ACCEPTED status pushed into chat, shared-cart addition from a second context and account creation. No actual microphone recording was tested.
- **Bonus evidence** includes the shared link flow, tested Hinglish requests, time-based suggestions and browser speech controls. Judge discretion and browser compatibility determine credit.

## Reproduce

After installing the development dependencies and Playwright Chromium, run `python verify.py` from the project root. It uses an isolated temporary SQLite database and a loopback port. It fails on lost baseline passes or a measured sample violation. Check [baseline](baseline.json), [final intent traces](results.json), [independent audit](audit-results.json), [regression tests](test_edges.py) and [architecture](ARCHITECTURE.md).

## Walkthrough points

1. The server verifies a short-lived approval against the exact cart, delivery profile, owner and price inside the placement transaction. Above ₹2,000 the original ID never works for placement, even with the high-value flag. A second preview consumes the first ID without extending expiry.
2. The planner acts only on a sufficiently specific request. It asks before selecting an alternative. The comparison view uses real eligible prices, ratings and delivery times. Cart-specific diet, allergy and budget restrictions also apply to later guest additions.
3. The original planner treated “yes?” as consent and matched “clear” inside a negative request. The added suite reproduced both. Approval now uses explicit whole-turn answers, and destructive commands use narrower matching. Stale browser revisions cannot confirm another tab’s preview.
