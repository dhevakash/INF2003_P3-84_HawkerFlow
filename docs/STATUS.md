# Current implementation status

HawkerFlow uses 14 MariaDB application tables and three MongoDB application
collections: reviews, profiles and external_examples. The local Compose
MongoDB service is the local development default; the released AWS application
uses Atlas. The public demonstration is https://3.27.224.75/; deployment, certificate
renewal and test evidence are in [Phase 7E](../evidence/PHASE7E_COMPLETION.md).
The active roles are Admin, Staff and Customer. The current permission matrix is
ROLE_PERMISSIONS.md; historical implementation notes are in evidence/HISTORY.md.

Implemented: customer signup/birthday, protected account management, menu editing,
Admin-only recipe editing, multi-item checkout, saved receipts, audited stock and
points corrections, delivery retry protection, stock movements, reorder warnings,
historical-average forecasts, purchase-linked review CRUD, anonymous shared feedback,
Staff replies, preferences, SQL views/CTEs/window rankings/nested spending queries,
MongoDB aggregation, text sentiment, pagination/filters and interactive report charts.

The recent forecasting fixture uses normal deliveries, checkout, points and stock
movement services. It labels its own dish/ingredients/reviews and preserves original
balances. It is explicitly created through the CLI and never runs on app startup.

## Limits to explain honestly

- Completed orders cannot be edited, deleted, refunded or voided through the app.
- There is no payment gateway. Checkout records cash sales.
- Forecasts assume demand resembles the selected historical period. Supplier lead
  times, spoilage, future deliveries and seasonality are excluded.
- VADER is a rule-based English estimate. Its compound score is not confidence.
- SQL and MongoDB do not share a distributed transaction. Review creation verifies
  the SQL purchase first; MongoDB failure does not reverse a completed SQL sale.
- Pagination uses offsets. New records can shift later pages while someone browses.
- Expiry batches, supplier purchase orders and stock transfers remain outside
  this implementation. Hosting is a single-VPS university demonstration, not a
  highly available production service.
- Phase 7E includes actual native Chrome screenshots and session checks. A teammate's
  fresh-machine setup rehearsal remains distinct and has not been claimed here.
- The supplied 1,000-row UCI Yelp subset is imported and evaluated separately in
  `external_examples`. Four repeated source rows are preserved; source identities
  remain unique. See data/README.md and evidence/DATASET_INTEGRATION.md.

Use the [final evidence index](../evidence/EVIDENCE_INDEX.md) and
[master technical evaluation](MASTER_TECHNICAL_EVALUATION.md) for current
phase-specific results. `evidence/CURRENT_VERIFICATION.md` is an older
historical verification snapshot. Do not quote its pass counts as a new run.
