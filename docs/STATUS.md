# Current implementation status

HawkerFlow uses 14 MariaDB application tables and three MongoDB application
collections: reviews, profiles and external_examples. The local Compose
MongoDB service is the local development default; the released AWS application
uses Atlas. The primary demonstration is https://hawkerflow.app/ through Cloudflare;
https://3.27.224.75/ remains the direct fallback. See the [Phase 8D configuration](PHASE8D_DOMAIN_CONFIGURATION.md)
and [read-only verification](../evidence/PHASE8D_COMPLETION.md). Phase 7E evidence remains historical.
Phase 8D recorded the manual infrastructure configuration. The approved integrated
application, including HF8B-06, was deployed in [Phase 8F](../evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md).
Three-role browser refresh checks passed; both databases and infrastructure were preserved.
The active source directory is `/home/ubuntu/hawkerflow-releases/3f914e2`;
the older source/image remains available for rollback. Local app remains stopped.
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


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `3f914e2` | `5c07ff05cb64971ee54f2f19d95e1882c1448153` |
