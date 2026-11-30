# Phase 8C final local regression results

29 November 2026 (Singapore). Baseline `5c082139ae970c75bc32c75ef137454b1819f8ed`. The regression used an isolated Docker Compose project, `hfphase8c`, with fresh MariaDB 11.4.13 and MongoDB 8.0.34 volumes, Python 3.12.16 and Node 24.14.0. The application used loopback port 18090, the UUID-based UI fixture used 18097, and database ports were not published. The existing team development stack and production were outside scope.

| Run | Pass | Fail | Skip | Deselected |
|---|---:|---:|---:|---:|
| Backend `-m "not integration"` | 452 | 0 | 6 | 56 |
| Opt-in real MariaDB/MongoDB `tests/integration` | 53 | 0 | 0 | 0 |
| Real dataset/feedback modules with integration toggles | 10 | 0 | 0 | 0 |
| Standard npm jsdom suite | 98 | 0 | 0 | 0 |
| Additional auth-persistence and private-health jsdom tests | 3 | 0 | 0 | 0 |
| Final real-HTTP UI jsdom fixture suite | 15 | 0 | 0 | 0 |
| Native Chrome smoke, 158.0.8127.37 | 3 role flows | 0 | 0 | — |

The opt-in runs exercise subsets deselected in the default command. The default suite's six skips are retained environment-gated or opt-in entries. The analytics command also repeats non-integration cases in its two modules. These counts describe invocations and should not be summed as unique tests. Pytest reports an upstream Starlette TestClient deprecation warning.

The first repaired real-HTTP UI run had 14 passes and one stale assertion requiring a menu without the supported shared reviews item. After aligning that assertion with the deployed interface, the full run passed. The initial native-Chromium scratch script needed to look up the cookie on its scoped `/api` path and target the mobile navigation control by ID. The final native run passed.

## Commands

From an isolated checkout with equivalent QA services, the application image and disposable stores:

```powershell
docker exec hfphase8c-app-1 python -m pytest -m "not integration" -q -p no:cacheprovider
npm.cmd ci --prefix tests/ui
npm.cmd test --prefix tests/ui
node --test tests/ui/auth-persistence.test.mjs tests/ui/private-health.test.mjs
$env:RUN_UI_INTEGRATION = '1'
$env:UI_TEST_BASE_URL = 'http://127.0.0.1:18097'
npm.cmd run test:api --prefix tests/ui
```

The UI endpoint was served by `python -m tests.ui.serve_fixture` in a separate container on the QA network. It required a fresh UUID-based `hawkerflow_ui_<32 lowercase hex>_test` schema, matching `UI_FIXTURE_DATABASE` and `MONGO_DATABASE`, the disposable app's local SQL/Mongo URLs, and `RUN_UI_INTEGRATION=1`. The UI runner positively matches the fixture marker and served app JavaScript.

```powershell
$test = 'hawkerflow_phase8c_test'
# Use only the credentials of the disposable QA server.
$u = 'mysql+pymysql://root:<local-test-password>@mariadb:3306/' + $test
$server = 'mysql+pymysql://root:<local-test-password>@mariadb:3306/mysql'
docker exec -e RUN_DB_INTEGRATION=1 -e "TEST_DATABASE_URL=$u" -e TEST_MONGO_URI=mongodb://mongo:27017 -e "TEST_MONGO_DATABASE=$test" -e RUN_BACKEND_ROLE_INTEGRATION=1 -e "ROLE_API_TEST_DATABASE_URL=$u" -e ROLE_API_TEST_MONGO_URI=mongodb://mongo:27017 -e RUN_INITIAL_ADMIN_INTEGRATION=1 -e "INITIAL_ADMIN_TEST_SERVER_URL=$server" -e RUN_STOCK_PLANNING_INTEGRATION=1 -e "STOCK_CHECK_DATABASE_URL=$u" -e "STOCK_CHECK_DATABASE=$test" -e STOCK_CHECK_MONGO_URI=mongodb://mongo:27017 -e STOCK_CHECK_MONGO_DATABASE=hawkerflow_phase8c_stock_test hfphase8c-app-1 python -m pytest -q -p no:cacheprovider tests/integration
docker exec -e RUN_DATASET_INTEGRATION=1 -e RUN_FEEDBACK_INTEGRATION=1 -e MONGO_DATABASE=hawkerflow_phase8c_analytics_test hfphase8c-app-1 python -m pytest -q -p no:cacheprovider tests/test_external_sentiment.py tests/test_feedback_insights.py
docker exec -e MONGO_DATABASE=hawkerflow_phase8c_yelp_test hfphase8c-app-1 python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker exec -e MONGO_DATABASE=hawkerflow_phase8c_yelp_test hfphase8c-app-1 python scripts/evaluate_sentiment.py --dataset yelp
docker exec hfphase8c-app-1 python scripts/generate_database_docs.py --check
docker exec hfphase8c-app-1 python scripts/verify_database_docs.py
docker compose -f compose.production.yaml -f compose.ec2.yaml config --quiet
```

The real SQL suite used a fresh, empty precreated `hawkerflow_phase8c_test` schema. The role fixtures created their own per-test databases separately. The production configuration command ran in the scratch checkout with `PRODUCTION_SECRET_DIR` pointing to a dummy path. It validated Compose configuration only.

Run `python scripts/verify_phase5e_evidence.py` only in a disposable copy for a historical reproduction because it writes derived evidence files. The scratch invocation recomputed 2,460 observations and 82 rows without running benchmarks. A first container attempt stopped at missing raw input because the Docker build excludes evidence JSON. The complete host scratch checkout passed. The [canonical LF manifest](phase8c_canonical_performance_sha256.json) records all 14 sources, which match the existing Phase 5E manifest after LF normalisation in this checkout. This supersedes the earlier Phase 8A working-copy line-ending observation. Historical evidence remains intact.

## Coverage and limits

- Native Chrome used a disposable app on port 18097, a 390×850 Customer viewport and 1366×850 Staff/Admin viewports. All three signed in, navigated to an authorised screen, persisted across reload and another tab, logged out, and received 401 on protected identity afterwards. Customer and Staff received 403 on Admin Accounts. No uncaught page errors occurred.
- Staff saw **Contact email** in the browser. The real-HTTP regression also changed a fictional contact record, verified the displayed value, and confirmed the original login still worked while the contact-only address returned 401.
- The browser's real MariaDB-backed report calls returned 422 on both year-9999 reproductions and 200 for the allowed endpoint range. Unit tests exercise both bounds and reverse chronological input.
- Real-engine runs exercised checkout atomicity, concurrency, request-key retries, stock receipts and thresholds, loyalty adjustments, MongoDB validators and indexes, role CRUD and cross-database review checks. Dataset integrations checked aggregation and legacy validator upgrade. The import and evaluation reproduced all 1,000 Yelp examples and the [published metrics](../docs/FINAL_PROJECT_FACTSHEET.md#data-and-sentiment).
- Local security tests exercise Origin enforcement, private readiness, secure-cookie configuration, and expiry. Native smoke used development HTTP and checked the HttpOnly cookie. Public HTTPS, Atlas configuration, renewal and live credentials were outside 8C scope. No new capacity, production or benchmark results are claimed.

## HF8B-06 refresh follow-up

The prior HTML exposed the homepage and sign-in before the first `/api/auth/me`
response. The original Chrome fixture reproduced the visible flash when that
response was held. All three new role tests also observed the public screen
while the session request was pending on the original frontend.

The corrected HTML starts with both screens hidden and an accessible session
status. JavaScript reveals the appropriate view after session validation.
Anonymous sessions and a failed session-check request still show sign-in.
The existing API, cookie handling and logout request remain in use.

- `npm.cmd test --prefix tests/ui` passed 104 of 104. This now includes delayed-session tests for all three roles, anonymous and failed checks, and the existing refresh and logout test.
- `node --test tests/ui/private-health.test.mjs` passed 2 of 2.
- `npm.cmd run test:api --prefix tests/ui` passed 15 of 15 on the corrected loopback fixture.
- Chrome 158.0.8127.37 held both the main JavaScript asset and the session response in separate steps. At 390 px for Customer and 1366 px for Staff/Admin, neither the public screen nor the dashboard showed while pending. All three roles restored the correct workspace, opened a second signed-in tab, and returned to sign-in on reload after logout. No uncaught page errors occurred. All traffic used isolated local fixtures.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `5c082139ae970c75bc32c75ef137454b1819f8ed` | `c229f6a3086491c21ce7c5952d303bd4538c2ed5` |
