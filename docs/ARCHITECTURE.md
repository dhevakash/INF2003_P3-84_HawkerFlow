# Architecture and business rules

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

The app is a local classroom demonstration with fictional accounts and data.
Authentication reloads current account permissions, disabled-account sessions are
revoked, and shared review projections hide private order/customer/actor identifiers.
Production deployment, external payments and refunds remain outside the scope.

## Current reporting and sentiment

Orders, stock movements, points and review lists accept bounded offset/limit
pagination and Singapore calendar-date filters. The website requests paged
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
text hash and analysis time in the review document. A text-hash predicate prevents
backfill from overwriting analysis for a concurrently edited review. Star ratings
are not classifier input. Pending/missing analysis remains separate from neutral.

Primary model reference: https://github.com/cjhutto/vaderSentiment
Package version: https://pypi.org/project/vaderSentiment/3.3.2/
A small manually labelled check set and its errors are disclosed in the current
verification record; its score is not a claim of representative real-world accuracy.
