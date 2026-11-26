# Phase 5C verification — MongoDB Atlas application integration

Collected 2026-11-25 16:08–16:17 UTC (2026-11-26 00:08–00:17 Singapore time). This was an opt-in, isolated application test. The normal app stayed on local MongoDB; MariaDB was local for both apps. No default database switch, benchmark, volume deletion, commit, or push was performed.

## Configuration and pre-switch audit

The Atlas app was built from the current source and started with `compose.yaml` plus `compose.atlas.yaml` as a separate container, published only on `127.0.0.1:8081`. The running process reported that `MONGO_URI_FILE` selected `/run/secrets/mongo_atlas_uri`, the URI used the `mongodb+srv` scheme, and the database was `hawkerflow_current`; the URI itself was not logged. Both its MariaDB and MongoDB health fields were `connected`. The normal app on port 8080 also reported both databases connected.

Before starting the isolated app, `evidence/phase5c_preflight_mongo.json` showed matching source and Atlas BSON-aware content fingerprints, validators and indexes for all three collections. Counts were 40 reviews, 50 profiles and 1,000 external Yelp examples on each side. `evidence/phase5c_preflight_local.json` showed unchanged contents for all 14 MariaDB tables and all three local MongoDB collections compared with the Phase 4C operational baseline. No local changes since Phase 5B were detected by these checks.

## Endpoint and data checks

`evidence/phase5c_api.json` records **59/59 passing checks** against the isolated Atlas app. The checks covered:

| Area | Actual result |
| --- | --- |
| Startup and connectivity | HTTP 200 health; SQL and MongoDB both `connected` |
| Customer feedback | Customer read succeeded, returned existing feedback owned by that customer, and exposed no other customer's reviews; unauthenticated read returned 401 |
| Shared reviews | Customer read succeeded; all 40 reviews appeared in the paged result without private purchase/customer/audit IDs |
| Preferences | Customer `profiles/me` and Admin profile listing succeeded; Staff `profiles/me` returned 403 |
| Operational sentiment/insights | Staff and Admin aggregation endpoints returned 40 reviews; each sentiment distribution summed to 40; Customer received 403 |
| External Yelp analytics | Staff and Admin each received 1,000 total/evaluated examples, distribution, metrics, confusion and HawkerFlow theme comparison; Customer received 403 |
| Filtered browsing | `expected=negative&predicted=positive` returned 94 matching reviews; `theme=waiting_time` returned 57 matching reviews; invalid theme returned 422 |
| Cross-database ownership | Customer attempts to create or delete feedback for another customer's MariaDB purchase returned 404; Staff creation returned 403 |
| Temporary writes | Customer create/update/delete, Staff reply insertion, Admin reply deletion and direct MongoDB create/read/update/delete all succeeded |

The Atlas aggregation returned measured Yelp accuracy **0.646**, neutral prediction rate **0.245**, and confusion matrix: negative ground truth → 235 negative / 171 neutral / 94 positive; positive ground truth → 15 negative / 74 neutral / 411 positive. These are read from the API result in `phase5c_api.json`, not new benchmark measurements. Both temporary fixtures were removed. Atlas collection counts and fingerprints after the checks matched the before snapshot exactly.

## Failure behavior and local return

`evidence/phase5c_failure.json` records **7/7 passing checks** in a second disposable app configured with an unreachable loopback MongoDB endpoint. MariaDB stayed connected; health returned HTTP 200 with `mongo=unavailable`; feedback and Yelp routes returned HTTP 503 and the existing generic unavailable message. This simulates a MongoDB connection failure without disrupting Atlas and does **not** measure an actual Atlas outage, DNS failure, or authentication revocation. The health endpoint's HTTP 200 is a limitation for clients that ignore its status fields.

After both disposable containers were removed, `evidence/phase5c_fallback.json` confirmed the default app still selected the local MongoDB URI, had both databases connected, and returned 40 reviews through its feedback endpoint. `evidence/phase5c_final_mongo.json` confirmed local/Atlas equality again at 40/50/1,000 documents with matching authoritative validators and indexes. `evidence/phase5c_final_local.json` confirmed unchanged contents for all 14 MariaDB tables and three local MongoDB collections against the Phase 4C baseline.

## Tests and generated files

Focused unit/API suite: **78 passed, 1 skipped, 1 warning** in 26.29 seconds (`evidence/phase5c_pytest.txt`). The skipped test belongs to a separately gated integration path. The warning is a Starlette `httpx` TestClient deprecation; no failing test remained. An initial plain `pytest` invocation failed to import `app` in the disposable container; rerunning with `python -m pytest` used the repository's normal module path and passed. The real Atlas route checks above supply integration evidence independent of that suite.

New files: `scripts/verify_phase5c_atlas_app.py`, `scripts/verify_phase5c_failure.py`, `scripts/verify_phase5c_fallback.py`, `docs/ATLAS_APPLICATION_INTEGRATION.md`, this report, and raw evidence JSON files `evidence/phase5c_{preflight_mongo,preflight_local,api,failure,final_mongo,final_local,fallback}.json` plus `evidence/phase5c_pytest.txt`. The commands to reproduce them are in `docs/ATLAS_APPLICATION_INTEGRATION.md`. No application source, database configuration, database server setting or operational record was left changed.

## Remaining limitations and approval state

The outage check uses an unreachable substitute endpoint. The default health route does not change its HTTP status when MongoDB is unavailable. Atlas and local MongoDB do not replicate subsequent application writes automatically; a future production switch or return requires an explicit write reconciliation and a fresh consistency check. This phase is ready for review. Atlas has **not** been made the default operational database; that awaits approval.
