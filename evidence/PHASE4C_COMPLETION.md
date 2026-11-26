# Phase 4C individual action latency verification

## 1. What was implemented

The existing MariaDB and MongoDB application services were measured in **dedicated UUID-named test databases**. The final run covered 20 actions: CRUD for each database; transactional checkout, sales analytics and forecasting; embedded reply insertion, operational feedback aggregation and Yelp sentiment/theme analytics; and six corresponding real-HTTP API actions. A temporary ASGI wrapper measured backend processing only in the benchmark server. Normal application middleware was unchanged.

Each action had five untimed warm-ups and **30 measured repetitions**. The final run recorded 420 database-client samples and paired backend/HTTP observations for 180 API requests, giving **780 layer observations**. P95 uses nearest rank (29th of 30), and standard deviation is the sample statistic.

## 2. Files added or modified

| File | Purpose |
| --- | --- |
| `scripts/benchmark_actions.py` | Isolated fixture generation, direct DB/API measurements, plans and preservation hashes |
| `scripts/run_benchmark_actions.py` | Safe temporary MariaDB database creation, grant and cleanup |
| `scripts/report_benchmark_actions.py` | CSV, report and chart generation |
| `scripts/verify_benchmark_actions.py` | Independent artifact, calculation, fixture and live cleanup checks |
| `docs/TESTING.md` | Reproduction commands |
| `.gitignore` | Narrow exceptions so benchmark raw JSON and verification evidence can be reviewed in a later approved commit |
| `database/documentation/APPLICATION_LATENCY_ANALYSIS.md` | Full methods, statistical table, server diagnostics and limitations |
| `evidence/phase4c_raw_hf_perf_2e5752c29707.json` | Final raw run with all samples, plans and fingerprints |
| `evidence/phase4c_raw_hf_perf_fc895b6809c6.json` | Earlier successful pilot; excluded from final tables because transaction integrity assertions were added later |
| `evidence/phase4c_raw_measurements.csv` | 780 raw layer observations |
| `evidence/phase4c_latency_statistics.csv` | 26 statistical rows |
| `evidence/phase4c_server_plans.csv` | Seven diagnostic plan summaries |
| `evidence/phase4c_crud.png` / `.svg` | 3,000 × 1,650 pixel 300-dpi/vector chart |
| `evidence/phase4c_analytics.png` / `.svg` | 3,000 × 1,710 pixel 300-dpi/vector chart |
| `evidence/phase4c_api.png` / `.svg` | 3,600 × 1,740 pixel 300-dpi/vector chart |
| `evidence/phase4c_verification.json` | Machine-readable verification result |

## 3. Actual results and tests

The final run was collected **2026-11-25 13:33:38–13:33:45 UTC**. Selected measured medians:

| Action | Database-client median | Backend median | HTTP median |
| --- | ---: | ---: | ---: |
| MariaDB checkout | 8.717 ms | 16.530 ms | 17.996 ms |
| Sales analytics | 2.488 ms | 5.464 ms | 6.717 ms |
| Inventory forecast | 1.331 ms | 4.968 ms | 6.003 ms |
| MongoDB embedded reply | 0.309 ms | 8.421 ms | 10.382 ms |
| Operational feedback aggregation | 0.745 ms | 5.590 ms | 6.858 ms |
| Yelp sentiment and themes | 15.876 ms | 29.340 ms | 30.567 ms |

Direct database calls and corresponding API routes are separate runs with different surrounding work. Their medians must not be subtracted to infer overhead. Full mean, median, P95, sample standard deviation, minimum and maximum values are in the report and CSV. The seven EXPLAIN/ANALYZE diagnostics are separate, single executions.

- `python scripts/report_benchmark_actions.py`: **780** raw layer rows, **26** statistical rows and **seven** diagnostic plan rows generated.
- `python scripts/verify_benchmark_actions.py`: **16/16 checks passed**, including recalculated statistics, all samples, backend-versus-HTTP pairing, transaction outcomes, phase 4A count consistency, full-record fingerprint equality across both runs, secret-pattern screening and live temporary database/grant cleanup.
- `python -m py_compile` on all four Phase 4C scripts: passed.
- The three PNG graphs were visually checked for readable axes, labels and legends; SVG counterparts are available.

## 4. Preservation evidence

The isolated test SQL database finished with 140 orders, 140 order lines, 140 stock movements and 140 loyalty transactions; stock was **9,720.000** after 140 two-unit deductions from 10,000.000, and customer points were **700**. All 70 synthetic reviews had one reply, and the isolated external collection held a read-only copy of the **1,000 genuine Yelp examples**.

Both temporary databases were removed. Live checks found no database or MariaDB grant for either benchmark run. Before/after SHA-256 fingerprints matched for all **14 operational MariaDB tables and three application MongoDB collections**. No operational records or indexes were changed.

## 5. Remaining limitations

The measurements are a single run per action on a shared development host, using one synthetic branch, customer and menu item. SQLAlchemy transactional CRUD and PyMongo profile CRUD have different application and storage costs. The HTTP client and temporary API server share a container loopback interface, so browser rendering and external network latency are excluded. Server EXPLAIN times are diagnostic single executions, and comparable server-side write timing for checkout or CRUD was unavailable. The earlier pilot is retained as evidence but excluded from the final statistical tables.

## 6. Approval

**Ready for approval.** No changes were committed or pushed.
