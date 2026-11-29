# Final performance evidence: measurement layers and results

All figures below come from saved runs on 25 November 2026. The offline
[Phase 5E verifier](../scripts/verify_phase5e_evidence.py) matched every timed CSV
sample to its raw JSON source and independently recomputed mean, median,
nearest-rank P95, sample standard deviation, minimum and maximum for all
82 configurations. Its [result](../evidence/phase5e_evidence_verification.json)
records file hashes. The [unified statistical table](../evidence/phase5e_latency_statistics.csv)
contains every configuration with units in milliseconds; the original raw files
remain the measurement authority.

| Run | Timed layer observations | Statistical rows | Measurement meaning |
|---|---:|---:|---|
| [4B](../evidence/PHASE4B_COMPLETION.md) | 360 | 12 | Client-observed matched SQL/Mongo aggregation calls |
| [4C](../evidence/PHASE4C_COMPLETION.md) | 780 | 26 | 420 direct database calls plus 180 API requests measured twice: backend and HTTP |
| [5D](../evidence/PHASE5D_COMPLETION.md) | 1,320 | 44 | 480 local/Atlas representative database calls, 240 API requests measured twice, and 360 scalability calls |
| **Total** | **2,460** | **82** | Observation count across layers; **not** 2,460 independent requests |

The Phase 4C and 5D HTTP/backend figures are paired layers of the same requests.
Database-client timings include driver, network and result materialisation. Backend
processing spans request entry to response start in an instrumented temporary
server. HTTP timings span the client request and full response. Server-side EXPLAIN
and `executionStats` are separate one-off diagnostic invocations, never added to
the 2,460 timed samples. P95 is sorted observation 29 of 30
(`ceil(0.95 × 30)`); SD uses `n − 1`. Each configuration had five untimed warm-ups
and 30 measured repetitions. The retained Phase 4C pilot is excluded.

## Experimental configuration

The [Phase 4A configuration snapshot](../database/documentation/system_configuration.json)
and [summary tables](../database/documentation/CONFIGURATION_SUMMARY_TABLES.md)
record an 11th Gen Intel Core i7-1165G7 (4 physical/8 logical cores),
15.79 GiB installed RAM, 1.07 GiB available when collected, Windows 11 Home,
and a 475.46 GiB NVMe-bus workspace drive with 58.85 GiB available. These are
**host** observations at collection time, not allocated container memory or
guaranteed benchmark headroom. Docker set no explicit CPU or memory limits on
the three containers. The client ran Python 3.12.16, FastAPI 0.162.0,
SQLAlchemy 2.0.55, PyMySQL 1.2.3, PyMongo 4.19.0 and VADER 3.3.2; Docker
Engine 29.9.2 and Compose 5.6.1 were observed. The backend used one Uvicorn
worker and SQLAlchemy QueuePool size 5 with max overflow 10.

MariaDB was 11.4.13, InnoDB, REPEATABLE-READ, with a 128 MiB buffer pool and
151 maximum connections. Local MongoDB was 8.0.34/WiredTiger; Atlas reported
8.0.39-patch-a3d00565977. The Atlas deployment was a user-reported Free/M0
three-node replica set in AWS Singapore; the application user could inspect
database statistics but not cluster-wide `serverStatus` or monitoring history.
At the Phase 4A baseline, MariaDB contained 14 tables and two views. Exact
row counts were: branch_stock 75, branches 5, customers 50, ingredients 15,
loyalty_adjustments 1, loyalty_transactions 200, menu_items 20, order_lines
200, orders 200, recipe_components 60, stock_adjustments 0, stock_movements
675, stock_receipts 75 and users 54. The server-reported MariaDB table
`DATA_LENGTH` values summed to 327,680 B and `INDEX_LENGTH` to 491,520 B;
these are allocated metadata, not exact logical data size. Local MongoDB
contained 40 reviews, 50 profiles and 1,000 external examples. Its baseline
logical/allocated/index bytes were 18,264/36,864/122,880 for reviews,
4,900/20,480/40,960 for profiles, and 320,075/176,128/53,248 for
external examples. The
[Phase 5D configuration](../evidence/phase5d_config.json) reported 450,560 B
local and 884,736 B Atlas allocated application collection-plus-index storage
at that later snapshot. These allocations are database-level readings, not
free-tier usage or a physical-size equivalence claim. Exact 14-table row counts,
per-collection sizes, indexes and configuration limits are in the linked
configuration snapshots.

## Matched MariaDB/MongoDB review-tag workload (Phase 4B)

The table gives client-observed **mean / median / P95 / sample SD** in ms. Both
engines used identical generated input and independently verified equivalent
answers. The normalized SQL tag representation and MongoDB array representation
have different physical layouts.

| Rows | MariaDB baseline | MariaDB indexed | MongoDB baseline | MongoDB indexed |
|---:|---|---|---|---|
| 1,000 | 2.868 / 2.653 / 4.469 / 0.668 | 3.289 / 2.922 / 4.949 / 0.926 | 2.811 / 2.590 / 3.708 / 0.552 | 3.360 / 3.036 / 5.004 / 0.881 |
| 10,000 | 26.247 / 25.255 / 35.324 / 4.607 | 31.836 / 28.685 / 46.318 / 6.808 | 22.940 / 22.943 / 28.878 / 2.999 | 32.203 / 31.087 / 48.291 / 7.664 |
| 100,000 | 201.429 / 184.468 / 323.211 / 45.414 | 173.693 / 168.190 / 221.532 / 24.414 | 165.401 / 157.905 / 198.406 / 44.780 | 163.090 / 155.401 / 216.824 / 26.745 |

Using medians, the 100,000-row index reduced MariaDB latency by 8.8% and
MongoDB latency by 1.6%; at 10,000 rows it **increased** medians by 13.6%
and 35.5%, respectively. From 1,000 to 100,000 baseline rows, medians grew
69.5× in MariaDB and 61.0× in MongoDB. See the
[full statistical CSV](../evidence/phase4b_statistics.csv),
[plan summary](../evidence/phase4b_plan_summary.csv),
[scalability chart](../evidence/phase4b_scalability.svg) and
[index chart](../evidence/phase4b_index_effect.svg).

At 100,000 rows the MongoDB p95 increased from 198.406 to 216.824 ms while
its median fell. The saved index and analytics figures use a logarithmic
axis where labelled. Compare the labelled values and measurement layers.

The baseline SQL plan scanned the review table (`ALL`); the indexed plan used
`range` on the workload index. MongoDB changed from `COLLSCAN` to `IXSCAN`.
At 100,000 rows, the indexed MongoDB explain examined 40,047 documents and
80,094 keys versus 100,000 documents in baseline. These plans demonstrate
access-path changes, not a universal speedup. Single diagnostic execution times
must not be compared as if they were repeated client latencies.

## Individual database and application actions (Phase 4C)

Selected saved **mean / median / P95 / sample SD** in ms:

| Action and measurement layer | Four statistics (ms) |
|---|---|
| MariaDB create, database client | 1.583 / 1.467 / 2.240 / 0.322 |
| MariaDB read, database client | 0.797 / 0.717 / 1.136 / 0.182 |
| MariaDB update, database client | 1.897 / 1.764 / 3.027 / 0.441 |
| MariaDB delete, database client | 2.013 / 1.955 / 2.869 / 0.355 |
| MongoDB create, database client | 0.379 / 0.355 / 0.510 / 0.107 |
| MongoDB read, database client | 0.263 / 0.239 / 0.362 / 0.056 |
| MongoDB update, database client | 0.284 / 0.277 / 0.319 / 0.019 |
| MongoDB delete, database client | 0.300 / 0.274 / 0.454 / 0.066 |
| Transactional checkout, database client | 8.711 / 8.717 / 11.473 / 1.044 |
| Sales analytics, database client | 2.480 / 2.488 / 3.243 / 0.403 |
| Inventory forecast, database client | 1.374 / 1.331 / 2.153 / 0.406 |
| Embedded business reply, database client | 0.319 / 0.309 / 0.365 / 0.022 |
| Operational feedback aggregation, database client | 0.820 / 0.745 / 0.991 / 0.190 |
| Yelp sentiment/themes, database client | 15.951 / 15.876 / 17.925 / 0.832 |

The six corresponding HTTP endpoints have separate backend and HTTP rows in
[the full Phase 4C table](../evidence/phase4c_latency_statistics.csv).
For example, checkout backend median was 16.530 ms and HTTP median 17.996 ms;
Yelp analytics backend median was 29.340 ms and HTTP median 30.567 ms. These
API and direct-database runs have different surrounding work; subtracting their
medians does not identify driver or network overhead. The
[CRUD](../evidence/phase4c_crud.svg),
[analytical](../evidence/phase4c_analytics.svg) and
[API](../evidence/phase4c_api.svg) charts are reusable. The
[server-plan table](../evidence/phase4c_server_plans.csv) has five MariaDB
ANALYZE and two MongoDB explain diagnostics, with unavailable write server times
left unavailable.

## Local MongoDB versus Atlas (Phase 5D)

The same client and fixture definitions were used. Selected client-observed
**mean / median / P95 / sample SD** in ms:

| Operation | Local | Atlas |
|---|---|---|
| Ping, separately measured | 1.015 / 0.995 / 2.086 / 0.401 | 21.625 / 15.162 / 50.675 / 18.833 |
| Create | 1.388 / 1.328 / 1.996 / 0.524 | 26.097 / 24.179 / 53.028 / 12.336 |
| Read | 1.235 / 1.208 / 1.802 / 0.342 | 22.699 / 21.019 / 40.885 / 10.410 |
| Update | 1.175 / 1.164 / 1.706 / 0.329 | 19.084 / 15.960 / 33.989 / 7.146 |
| Delete | 1.326 / 1.363 / 1.850 / 0.328 | 45.141 / 28.554 / 138.522 / 42.357 |
| Embedded reply | 1.389 / 1.370 / 2.203 / 0.366 | 28.609 / 21.352 / 34.288 / 40.125 |
| Feedback aggregation | 2.873 / 2.819 / 3.558 / 0.525 | 18.989 / 15.348 / 35.239 / 8.657 |
| Yelp sentiment/themes | 58.338 / 57.439 / 90.255 / 14.984 | 114.877 / 94.797 / 337.008 / 73.819 |

The 5D Yelp workload and fixture path differ from Phase 4C; do not compare
their absolute latencies as a deployment effect. Representative API backend and
HTTP medians were 10.950/13.161 ms local versus 32.416/34.662 ms Atlas for
feedback, and 53.789/56.089 ms local versus 71.656/73.515 ms Atlas for Yelp.
All 16 API layer/target rows, including means, P95 and SD, are in
[the Phase 5D table](../evidence/phase5d_statistics.csv) and
[API chart](../evidence/phase5d_api.svg).

| Review-tag documents | Local baseline median | Local indexed median | Atlas baseline median | Atlas indexed median |
|---:|---:|---:|---:|---:|
| 1,000 | 3.995 | 3.958 | 18.863 | 16.035 |
| 10,000 | 27.055 | 36.501 | 31.752 | 46.431 |
| 100,000 | 224.656 | 245.416 | 198.439 | 202.474 |

Here the 100,000-row Atlas baseline median is lower than local, while the
1,000-row local median is lower. The [scalability chart](../evidence/phase5d_scalability.svg),
[operations chart](../evidence/phase5d_operations.svg) and
[explain summary](../evidence/phase5d_plan_summary.csv) show the complete
comparison. At 100,000 documents, both indexed plans examined 40,047
documents and 80,094 keys; the baseline plans examined 100,000 documents.
Atlas explain was available, but cluster-wide monitoring and `serverStatus`
were unavailable to this scoped application user.

## Interpretation and limits

The observations support only these workloads, fixture sizes and one shared
development host. Indexes reduced examined rows/documents but did not reliably
reduce client latency. MariaDB and MongoDB cannot be declared universally
faster from different CRUD schemas or these one-client trials. Local-versus-Atlas
differences also reflect TLS, replica acknowledgement, server version, shared
tier scheduling and host load; ping does not isolate network overhead. Tests did
not measure concurrent throughput, cold-cache performance, browser rendering
or variation across days. The 100,000-document Atlas fixture remained below
the recorded storage stop threshold, but that does not predict a larger tier's
cost or behavior. All 4B/4C/5D fixtures were isolated and cleaned; the
[Phase 5D preservation audit](../evidence/phase5d_final_mongo.json) and
[post-crash read-only recheck](../evidence/phase5d_postcrash_mongo.json)
confirmed the operational collections were preserved.
