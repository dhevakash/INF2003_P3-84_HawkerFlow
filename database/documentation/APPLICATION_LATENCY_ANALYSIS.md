# Phase 4C individual database operation and application latency

Measured 2026-11-25T13:33:38.830623+00:00 to 2026-11-25T13:33:45.144456+00:00 UTC, using the `database/documentation/system_configuration.json` Phase 4A baseline. Raw run: `evidence/phase4c_raw_hf_perf_2e5752c29707.json`. The final run has 20 operations, five warm-ups and 30 measured repetitions per operation. API actions have paired backend and HTTP observations.

## Report-ready latency table

| Operation | Layer | Mean ms | Median ms | P95 ms | Sample SD ms | Min ms | Max ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| mariadb_create | database_client | 1.583 | 1.467 | 2.240 | 0.322 | 1.260 | 2.669 |
| mariadb_read | database_client | 0.797 | 0.717 | 1.136 | 0.182 | 0.659 | 1.443 |
| mariadb_update | database_client | 1.897 | 1.764 | 3.027 | 0.441 | 1.398 | 3.071 |
| mariadb_delete | database_client | 2.013 | 1.955 | 2.869 | 0.355 | 1.606 | 2.909 |
| mariadb_checkout | database_client | 8.711 | 8.717 | 11.473 | 1.044 | 7.158 | 11.755 |
| mariadb_sales_analytics | database_client | 2.480 | 2.488 | 3.243 | 0.403 | 1.805 | 3.705 |
| mariadb_inventory_forecast | database_client | 1.374 | 1.331 | 2.153 | 0.406 | 0.899 | 2.515 |
| mongodb_create | database_client | 0.379 | 0.355 | 0.510 | 0.107 | 0.244 | 0.777 |
| mongodb_read | database_client | 0.263 | 0.239 | 0.362 | 0.056 | 0.218 | 0.467 |
| mongodb_update | database_client | 0.284 | 0.277 | 0.319 | 0.019 | 0.270 | 0.367 |
| mongodb_delete | database_client | 0.300 | 0.274 | 0.454 | 0.066 | 0.256 | 0.541 |
| mongodb_embedded_reply | database_client | 0.319 | 0.309 | 0.365 | 0.022 | 0.301 | 0.389 |
| mongodb_feedback_aggregation | database_client | 0.820 | 0.745 | 0.991 | 0.190 | 0.680 | 1.710 |
| mongodb_yelp_sentiment_themes | database_client | 15.951 | 15.876 | 17.925 | 0.832 | 14.902 | 18.552 |
| api_sales_analytics | backend_processing | 5.755 | 5.464 | 7.367 | 0.980 | 4.322 | 7.831 |
| api_sales_analytics | http_client | 6.988 | 6.717 | 8.911 | 1.119 | 5.165 | 9.013 |
| api_inventory_forecast | backend_processing | 5.107 | 4.968 | 6.406 | 0.753 | 3.894 | 6.937 |
| api_inventory_forecast | http_client | 6.211 | 6.003 | 7.496 | 0.955 | 4.691 | 9.347 |
| api_feedback_aggregation | backend_processing | 5.850 | 5.590 | 7.882 | 1.042 | 4.711 | 8.748 |
| api_feedback_aggregation | http_client | 7.147 | 6.858 | 9.126 | 1.131 | 5.828 | 10.239 |
| api_yelp_sentiment_themes | backend_processing | 30.407 | 29.340 | 39.601 | 4.417 | 25.399 | 44.776 |
| api_yelp_sentiment_themes | http_client | 31.811 | 30.567 | 41.391 | 4.532 | 26.691 | 46.384 |
| api_checkout | backend_processing | 18.863 | 16.530 | 23.268 | 9.571 | 13.582 | 67.601 |
| api_checkout | http_client | 20.439 | 17.996 | 25.164 | 9.615 | 14.927 | 69.215 |
| api_embedded_reply | backend_processing | 8.652 | 8.421 | 10.501 | 1.245 | 6.669 | 11.521 |
| api_embedded_reply | http_client | 10.535 | 10.382 | 12.440 | 1.401 | 8.130 | 13.680 |

P95 is nearest rank: the 29th sorted observation of 30; standard deviation uses n−1. The raw CSV has one row per observed layer and repetition. DB-client times include driver and communication plus result materialization. Checkout/analytics service calls also include application logic. Backend processing covers ASGI entry to response start. HTTP time covers the loopback request through complete response receipt on a persistent `httpx` connection. These layers overlap and must not be added or directly equated.

## Database server diagnostic execution evidence

| DBMS | Query | Diagnostic time ms | Rows/docs examined | Indexes used | Index keys examined | Unavailable reason |
| --- | --- | --- | --- | --- | --- | --- |
| MariaDB | sales_ranked | 0.204600033 | <derived3>:1, b:1, o:140 | b:name | Unavailable | Unavailable |
| MariaDB | sales_items | 0.334840291 | <derived2>:1, m:1, l:140 | m:name, l:menu_item_id | Unavailable | Unavailable |
| MariaDB | sales_above_average | 0.82224912 | c:1, o:140, <derived3>:1, orders:140 | none | Unavailable | Unavailable |
| MariaDB | inventory_forecast | 0.707294521 | b:0, s:1, <derived2>:1, stock_movements:140, i:1 | b:PRIMARY, s:PRIMARY, <derived2>:key1, stock_movements:branch_id, i:PRIMARY | Unavailable | Unavailable |
| MariaDB | crud_read | 0.001216842 | ingredients:0 | ingredients:PRIMARY | Unavailable | Unavailable |
| MongoDB | feedback | 1 | 70 | none | 0 | Unavailable |
| MongoDB | yelp_sentiment_themes | 20 | 1000 | source_1_source_row_1 | 1000 | Unavailable |

MariaDB timings come from one `ANALYZE FORMAT=JSON` query execution per listed SELECT; full traditional EXPLAIN and ANALYZE plans are in the raw JSON. MariaDB rows are listed per plan table as `r_rows × r_loops`; derived-table counts may overlap base-table work. MariaDB does not expose a comparable keys-examined counter in these plans. MongoDB times are final-stage `executionTimeMillisEstimate` from one `explain` execution; cursor `totalDocsExamined` and `totalKeysExamined` are separately recorded. No comparable aggregate server time was available for the measured CRUD writes, embedded reply or multi-statement checkout. Diagnostic executions are separate from and not interchangeable with 30-sample client observations.

## Fixtures and method

The runner created one UUID-named dedicated MariaDB database and one MongoDB database. MariaDB used the authoritative 14 SQLAlchemy tables and existing sales views. Synthetic fixtures contained one branch, customer, staff user, menu item, ingredient, recipe and stock row. Seventy untimed checkout fixtures produced 70 orders and synthetic feedback reviews. The test MongoDB external collection received a read-only copy of all 1,000 genuine UCI Yelp examples; no Yelp source record was updated. CRUD operations used separate disposable ingredient/profile records. Checkout and embedded-reply writes each used unique IDs, so all 30 measured calls performed actual writes. Sales, forecast, feedback and Yelp analytics called the existing application services. The temporary API server used the same routes and dedicated databases, with a temporary ASGI `Server-Timing` wrapper enabled only for that process. It recorded durations, never request bodies, review text or credentials. No persistent production middleware or database configuration changed.

## Transaction and preservation verification

After the direct and API measurements, the isolated SQL database held 140 orders, 140 order lines, 140 stock movements and 140 loyalty transactions. The test stock balance was 9,720.000 from a 10,000.000 opening balance, and customer points were 700. All 70 synthetic reviews had one embedded reply; the external collection held 1,000 Yelp examples. The dedicated SQL and MongoDB databases were removed, and the runner reported exact before/after fingerprints unchanged for all 14 operational SQL tables and three application MongoDB collections. Temporary grants were revoked by the host orchestrator.

## Limitations

This is one isolated run per action on a shared development host. Only one branch, customer and menu item were seeded, so sales and forecast plans do not represent large production datasets. MariaDB CRUD uses SQLAlchemy sessions and commits; MongoDB CRUD uses PyMongo commands on profile documents, so the chart compares application actions with different schemas and transaction costs, not identical DBMS primitives. The API client ran on the same container loopback interface as the temporary server; internet and browser rendering latency are excluded. Single diagnostic EXPLAIN executions are not distributions. No CPU profiling, concurrency load or heavy benchmark was run.

## Reproduction

From the repository root: `python scripts/run_benchmark_actions.py`, then `python scripts/report_benchmark_actions.py` and `python scripts/verify_benchmark_actions.py`. The orchestrator uses MariaDB root access within its container to create and grant only the exact temporary database, then revokes that grant and drops the database in `finally`. It does not print credentials, URLs or sensitive payloads. Raw JSON, raw/summary CSV and 300-dpi PNG/SVG charts are saved under `evidence/`. The earlier `phase4c_raw_hf_perf_fc895b6809c6.json` was a successful pilot that preceded the added test-transaction integrity assertions; the final report tables use only the integrity-checked run.
