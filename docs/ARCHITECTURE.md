# Architecture and business rules

## Current deployed ingress (Phase 8D)

The primary website is **https://hawkerflow.app/**: browser → Cloudflare edge TLS →
Full (strict) HTTPS to EC2 Nginx → loopback FastAPI → persistent EC2 MariaDB / MongoDB
Atlas. The existing **https://3.27.224.75/** route intentionally bypasses Cloudflare
and remains a fallback. The owner reports Full (strict); the read-only inspection
independently validates both origin certificates, enabled sites and public endpoints.
The updated [system diagram](diagrams/system-architecture.svg) shows this topology.
Local Docker Compose remains an independent development stack with local MongoDB.
See [exact configuration and verification boundaries](PHASE8D_DOMAIN_CONFIGURATION.md).
Phase 8D makes no application deployment; earlier logical descriptions remain applicable.

For the complete Phase 2 design pack, see [DATABASE_DESIGN.md](DATABASE_DESIGN.md),
the [diagram catalogue](diagrams/README.md), [relational dictionary](RELATIONAL_DATA_DICTIONARY.md),
[document dictionary](MONGODB_DOCUMENT_DICTIONARY.md) and [query catalogue](ADVANCED_QUERIES.md).
These describe the declared implementation. The Phase 3 after-audit records that
the local SQL and MongoDB schemas were synchronised with those declarations.

The browser calls FastAPI over HTTP. The backend checks identity and permissions before calling the transactional SQL services or the MongoDB document operations. Clients never connect directly to either database.

| Data | Owner | Reason |
|---|---|---|
| Branches, customers, users, menu, ingredients, recipes | MariaDB | Structured references and cross-row integrity |
| Stock, receipts/movements, orders/lines and points ledger | MariaDB/InnoDB | Atomic changes and locked balances |
| Purchase reviews, optional category ratings, replies | MongoDB | Nested optional fields read together with a review |
| Customer preferences | MongoDB | Optional arrays with independent document updates |
| External UCI sentence examples | Separate MongoDB collection | No authentic relationship to operational purchases |

Customer/order/branch identifiers are copied into review documents only after SQL purchase ownership is checked. There are no cross-database foreign keys or distributed transactions. A MongoDB failure must not undo a completed SQL checkout. Keeping these stores consistent under customer/order deletion is a future lifecycle concern; completed orders are retained by the application.

## Checkout rules

1. Authenticated Staff/Admin submits a unique request key and cart.
2. An existing matching request returns the original result. A changed payload using that key is rejected.
3. Load and lock menu rows; require active items and configured recipes.
4. Sum ingredients across all cart lines. Lock affected branch-stock records in ingredient order and reject shortages.
5. Lock the customer's points balance. Validate redemption.
6. Insert the order and historical price snapshots, deduct stock, append movement/points ledgers and commit once. Any exception rolls back the transaction.

Teaching assumptions: currency is SGD; 100 points redeem SGD 1; points earned are the whole-dollar floor of the amount after redemption; recipes and stock quantities use grams throughout the seed. Money is SQL DECIMAL/Python Decimal. A redemption cannot exceed either the existing point balance or the subtotal. No discount, refunds, taxes, payment gateways or expiry allocation are implied beyond these rules.

The menu-row locks also prevent price edits while a checkout snapshots its prices. They can serialize sales of the same menu item across branches, which is a performance trade-off to measure and refine. Admin recipe updates use the same menu-row lock and compare the previously displayed recipe before saving. SQL sessions are request-scoped; one Session is never shared by concurrent requests.

## NoSQL design

`reviews`: one document per completed order; unique `order_id`; integer rating 1-5; text; up to ten unique tags; optional food/service/value ratings; at most twenty embedded business replies. A conditional atomic append prevents reply-array overflow. `profiles`: unique `customer_id` with bounded preference arrays. Both application input validation and database validators are used.

The benchmark uses uniquely named `bench_*` tables and collections for each run, verifies equal answers, and removes only its own temporary data after saving results.

## Official implementation references

- SQLAlchemy transactions: https://docs.sqlalchemy.org/en/20/orm/session_basics.html
- MariaDB `FOR UPDATE`: https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/for-update
- MongoDB schema validation: https://www.mongodb.com/docs/manual/core/schema-validation/
- FastAPI JWT authentication guidance: https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/

## Operating scope

Local Compose uses its own MariaDB and MongoDB volumes and fictional demo records.
Phase 7E published a shared academic demo; Phase 8D added the custom domain and
Cloudflare route shown above. Nginx, FastAPI and persistent MariaDB run on Sydney EC2.
FastAPI uses TLS to reach MongoDB Atlas, reported in Singapore. The architecture
graphic depicts logical query ownership. The [release evidence](../evidence/PHASE7E_COMPLETION.md)
documents the network boundary. The two environments maintain independent data.

Authentication reloads current permissions, disables sessions through account
status/session version checks, and shared review projections hide private
order/customer/actor identifiers. External payments and refunds are outside the app scope.

## Current reporting and sentiment

Orders, stock movements, points and review lists accept bounded offset/limit
pagination and Singapore calendar-date filters covering years 1001 through 9998
in the Phase 8C candidate. The website requests paged
responses; legacy API list responses remain available unless `paged=true` is set.
Ownership predicates are applied before counts, filters and pagination, so the
metadata cannot reveal another customer's private history. Review paging sorts
by date and `_id` to break timestamp ties.

Sales report filters use bound SQL parameters, preserve zero-sale branches in the
left join, and rank aggregated revenue with a window function. Dish sales use
historical line prices before points discounts. Branch revenue uses order totals
after discounts. Those figures answer different questions and need not match.

Feedback reports use a MongoDB `$match` followed by `$facet` to calculate complaint
tags, monthly ratings, sentiment counts, per-branch sentiment and total reviews
from the same complete filtered input. List pagination does not truncate aggregates.
Monthly groups retain UTC boundaries; UI date filters represent Singapore days.

Sentiment is VADER 3.3.2, an offline English lexicon/rules baseline. The module
`app/services/sentiment.py` runs on review creation/editing and through an explicit
backfill CLI. It stores the label, compound polarity score, method version,
text hash and analysis time in the review document. The hash detects stale results;
the update predicate matches the original text and document ID to avoid overwriting
analysis for a concurrently edited review. Star ratings
are not classifier input. Pending/missing analysis remains separate from neutral.

Primary model reference: https://github.com/cjhutto/vaderSentiment
Package version: https://pypi.org/project/vaderSentiment/3.3.2/
A small manually labelled check set and its errors are disclosed in the current
verification record; its score is not a claim of representative real-world accuracy.

## External Yelp evaluation

`app/services/external_sentiment.py` reuses the operational VADER analyser without
writing to operational reviews. The importer validates the complete 1,000-row,
balanced source before writes and refuses conflicting stored ground truth. A unique
`(source, source_row)` index makes imports repeatable; original repeated text remains.
The existing binary `sentiment` field is ground truth; optional `prediction` is derived.

MongoDB `$match`, `$set`, `$facet`, `$group`, `$expr`, `$sort` and `$project` compute
truth/prediction distributions, confusion counts, correct/incorrect totals,
misclassified row references and duplicates. Python independently recomputes the
confusion matrix and rejects disagreement before producing the evaluation report.
Metrics retain neutral abstentions as errors against the two ground-truth classes.
The read-only Staff/Admin Feedback Insights section now exposes these aggregates,
filtered external review inspection and shared keyword-based theme comparisons.
`app/services/feedback_insights.py` uses MongoDB aggregation and reuses the existing
metric arithmetic; it never modifies predictions or creates operational foreign keys.
See [Feedback Insights](FEEDBACK_INSIGHTS.md) for rules, scope and actual results.
