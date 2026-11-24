# Current implementation status

HawkerFlow uses 14 MariaDB application tables and MongoDB review/profile documents.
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
- Expiry batches, supplier purchase orders, stock transfers and production hosting
  remain outside this implementation.
- A native-browser visual audit and a teammate's fresh-machine rehearsal require
  access to those environments; DOM checks are not screenshot proof.
- The optional external UCI dataset is not bundled. Its importer requires the real
  attributed 1,000-row source. External sentences never impersonate purchases.

Use evidence/CURRENT_VERIFICATION.md for actual test/evaluation results. Do not
quote historical pass counts or an unrun integration suite as current evidence.
