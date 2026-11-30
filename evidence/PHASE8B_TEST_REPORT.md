# Phase 8B functional QA report

Tested 29 November 2026 (Singapore), source `5c082139ae970c75bc32c75ef137454b1819f8ed`. The [matrix](PHASE8B_TEST_MATRIX.md) records the environment and result for each area. The [bug register](PHASE8B_BUG_REGISTER.md) separates reproduced product issues from harness defects.

## Summary

- **Two application findings:** the Staff customer form does not make the contact/sign-in email split clear, and the report accepts dates beyond its advertised upper year.
- **Three test tooling findings:** the real-HTTP UI harness drops cookies, four assertions use old behaviour, and the real-role fixture interferes with savepoints and retains an obsolete account response assertion.
- The real-engine integrity tests that executed successfully exercised concurrent checkout/retry, delivery replay, points redemption and rollback, recipe/stock concurrency, MongoDB validation, uniqueness and ownership. They inspected actual recorded orders, balances and histories.
- Public production checks were limited to unauthenticated GET with normal TLS. Production authenticated browser and native layout were not completed. A run with jsdom or Python cookie handling is not evidence about native browser paint, console or multiple actual tabs.

## Environments and provenance

The production entry point returned `200` and TLS verification code `0` to `curl.exe -sS -o NUL -w "%{http_code} %{ssl_verify_result}" --max-time 12 https://3.27.224.75/`. No credentials, role reads, writes, security probes or infrastructure actions were used against production.

Writes were confined to a `git archive HEAD` copy in the temporary directory and Docker Compose project `hfphase8b`. Its local app was bound to `127.0.0.1:18080`. Its MariaDB and MongoDB had separate named volumes and no published ports. The existing project containers were separate. Python 3.12.16, MariaDB 11.4.13 and MongoDB 8.0.34 were observed. The real UI fixture used its own UUID-named `*_test` database and localhost port 8097. Browser/controller tests used jsdom. Browser tool inventory returned “The browser access host is unavailable.” There were no screenshots to attach.

## Commands and results

Executed from the archived source directory. The following PowerShell prefix was used for container runs:

```powershell
$dc = @('compose','-p','hfphase8b','-f','compose.yaml','-f','../qa.yaml')
docker @dc up -d --build
docker @dc exec -T app python -m app.cli init-db
docker @dc exec -T app python -m app.cli seed
docker @dc exec -T app python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker @dc exec -T app python scripts/evaluate_sentiment.py --dataset yelp
docker @dc exec -T app python -m pytest -m "not integration" -q -p no:cacheprovider
npm.cmd ci --prefix tests/ui --no-audit --no-fund
npm.cmd test --prefix tests/ui
node --test tests/ui/auth-persistence.test.mjs tests/ui/private-health.test.mjs
```

| Run | Precise test command (inside app unless Node) | Passed | Failed | Errors | Skipped | Deselected |
|---|---|---:|---:|---:|---:|---:|
| General backend | `python -m pytest -m "not integration" -q -p no:cacheprovider` | 448 | 0 | 0 | 6 | 56 |
| General UI | `npm.cmd test --prefix tests/ui` | 98 | 0 | 0 | 0 | 0 |
| Cookie and health UI, separate from npm default | `node --test tests/ui/auth-persistence.test.mjs tests/ui/private-health.test.mjs` | 3 | 0 | 0 | 0 | 0 |
| Existing real backends, first run | `python -m pytest -m integration -q -p no:cacheprovider tests/integration` | 27 | 0 | 26 | 0 | 0 |
| Role suite with tables only | `python -m pytest -q -p no:cacheprovider tests/integration/test_backend_roles_real.py` | 0 | 0 | 26 | 0 | 0 |
| Role suite with schema and fresh synthetic orders | Same focused command, after `app.cli seed --sql-only` against the role DB | 21 | 5 | 0 | 0 | 0 |
| Real Mongo feedback and Yelp filters | `python -m pytest -q -p no:cacheprovider tests/test_feedback_insights.py -m integration` | 1 | 0 | 0 | 0 | 1 |
| Real HTTP controller, as checked in | `npm.cmd run test:api --prefix tests/ui` | 0 | 14 | 0 | 0 | 0 |
| Real HTTP controller, temporary cookie adapter | `node --test tests/ui/phase8b-adapter.test.mjs` in the archived scratch copy only | 10 | 4 | 0 | 0 | 0 |

Count rows overlap for repeated cases; do not sum as distinct tests. First-run role errors were missing schema; second focused run identified the required seeded orders. The seeded result leaves five actual test failures with the signatures in HF8B-05. Tests used `RUN_DB_INTEGRATION=1`, `RUN_BACKEND_ROLE_INTEGRATION=1`, `RUN_STOCK_PLANNING_INTEGRATION=1` and `RUN_INITIAL_ADMIN_INTEGRATION=1` on the opt-in runs. The matching SQL URL variables pointed to `hawkerflow_phase8b_test` (real and stock), `hawkerflow_roles_test` (roles), and the disposable MariaDB server (UUID-named initial Admin fixtures). The Mongo URI was the private Compose hostname; DBs used the paired names and `hawkerflow_phase8b_stock_test`. The feedback run used `RUN_FEEDBACK_INTEGRATION=1` and `MONGO_DATABASE=hawkerflow_phase8b_feedback_test`.

For the real-HTTP UI run, `python -m tests.ui.serve_fixture` was launched with `RUN_UI_INTEGRATION=1`, a fresh `UI_FIXTURE_DATABASE` matching the SQL/Mongo URLs, and a binding at 8097. The Node runs used `RUN_UI_INTEGRATION=1` and `UI_TEST_BASE_URL=http://127.0.0.1:8097`. The adapter was a temporary copy of the test file, with cookie/Origin transport only. Application files and committed tests were unchanged.

## Selected direct real-HTTP and database evidence

- Logged in Customer, Staff and Admin on the seeded localhost application. Checked local cookie login, re-use across requests, logout revocation, incorrect credentials, and ordinary unauthenticated/incorrect-role denials. No app session refresh failure reproduced under those conditions.
- Loaded Customer menu, branches, own purchase history, loyalty, profile and shared reviews. Staff/Admin could open supported operations/reports. Confirmed a contact update changes the displayed contact but not the login identity, while the untouched comparison customer stayed identical.
- A historical range before any seed orders returned five zero-sale branches, no sold items, no matched orders, and `total_reviews=0`. A reversed date range returned 422. The year-9999 discrepancy is recorded separately.
- Fresh Yelp import/evaluation processed 1,000 source records. HTTP report returned 64.60% accuracy, 24.50% neutral predictions and the reference confusion counts. A deliberately non-matching search returned no metrics; the dedicated real-Mongo case checked theme counting, filter semantics, paging and pending predictions. Source-record cross-checks for branch/item totals, forecast usage and feedback facets are documented in [Phase 8A](PHASE8A_FACT_CHECK.md); Phase 8B added fresh fixture and filtered API checks.
- The real-engine suites check actual persisted records under concurrency, including one order for duplicate retries, one successful sale for the final portion, rollback on failed redemption/stock and preservation of historical orders. The two successful normal HTTP review/profile and review-reply workflow cases should not be confused with the failed shared-connection fixture.

## Remaining verification and gate

Outstanding: designated-account production browser workflows, actual mobile/desktop layout and console, and native screenshots. A two-hour production session soak was outside the run; expiry was checked with local test fixtures. Automatic approval review blocked the attempted `docker compose -p hfphase8b ... stop mongo` command with “blocked by policy”; no container was stopped by the rejected command. Simulated readiness/degradation tests were used in its place.

No application fix, deployment, commit or push. Phase 8C requires approval.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `5c082139ae970c75bc32c75ef137454b1819f8ed` | `c229f6a3086491c21ce7c5952d303bd4538c2ed5` |
