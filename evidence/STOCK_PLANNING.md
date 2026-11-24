# Stock management and forecast verification — 18 November 2026

Implemented and deployed locally at http://localhost:8080. Shared Compose settings
were not changed; the existing ignored local override remains in use.

## Delivered

- Staff/Admin reorder levels, low/out-of-stock text warnings, branch/low-stock filters.
- Delivery references and request-key retry protection. Stock, receipt and movement
  commit together. Two genuine deliveries with different keys both count.
- Staff/Admin Stock forecast page with branch, usage period and coverage controls.
- Forecast CTE aggregates recorded sale movements, excludes receipts/corrections,
  and divides by every completed Singapore day in the selected period.
- No-usage state and visible formulas/assumptions. No automatic purchasing or stock changes.
- Recipe writes remain Admin-only; Customer stock access remains forbidden.
- Migration 006, current SQL DDL, ER fields, short usage guide and UI checks in CI.

## Actual checks

| Check | Result |
|---|---|
| Full non-integration Python suite, Windows Python 3.13, locked dependencies | 392 passed; 6 opt-in migration checks skipped |
| Browser DOM interaction suite, Node/jsdom, mocked HTTP responses | 64 passed |
| Real MariaDB stock tests, Python 3.12 Docker | 3 passed |
| DOM flows against running application HTTP APIs | 3 passed |
| Migration 006 first run / second run | applied / already_applied |
| JavaScript syntax and Git whitespace checks | passed |

The real MariaDB tests cover concurrent identical deliveries (one receipt), a
delivery concurrent with checkout (both movements preserved), and a manually
checked 7-day forecast. Uniquely owned temporary SQL rows were removed afterwards.
No additional permanent database was created. Other opt-in integration suites
were not rerun. The Python run reported the existing TestClient deprecation warning.
DOM checks are functional evidence, not a full visual/native-browser layout audit.

## Preservation

Before/after hashes match for every original column/row in all 14 SQL tables,
and every document in all 3 existing MongoDB collections. After cleanup:
200 orders, 53 users, 75 stock receipts, 675 stock movements and 40 reviews.
Existing quantities, points, prices, recipes and review contents were preserved.
Reorder levels initialise to zero; historical receipt references initialise empty
and historical retry fields remain NULL. Temporary checks can leave gaps in SQL
auto-increment IDs; they do not remove any original record.

## Limits and sharing

The seed's historical sales may produce no recent usage for 28 days; selecting
90 days demonstrates the recorded older consumption. Estimates ignore demand
changes, supplier lead time, spoilage and future deliveries. API callers must
reuse their request key; older callers omitting it receive a new key per call.
The browser retains retry keys for unchanged failed submissions in the signed-in
session; it does not persist unfinished forms across browser reload/sign-out.

Changes are local, not committed/pushed. Teammates pulling this version with
existing databases need migration 006 once, using docs/STOCK_MANAGEMENT.md;
fresh databases include the fields through init-db. No team port change is needed.
