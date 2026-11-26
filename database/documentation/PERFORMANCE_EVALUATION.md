# Phase 4B matched review-tag aggregation benchmark

Executed 2026-11-25T13:18:18.740697+00:00 to 2026-11-25T13:19:18.572100+00:00 UTC. Configuration baseline: `database/documentation/system_configuration.json` (collected 2026-11-25T13:09:54.211703+00:00).

## Client-observed latency

| Records | DBMS | Phase | Mean ms | Median ms | P95 ms | Sample SD ms | Min ms | Max ms | Index Δ median | Scale vs 1k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | mariadb | baseline | 2.868 | 2.653 | 4.469 | 0.668 | 2.189 | 4.859 | +0.0% | 1.00× |
| 1,000 | mongodb | baseline | 2.811 | 2.590 | 3.708 | 0.552 | 2.143 | 4.010 | +0.0% | 1.00× |
| 1,000 | mariadb | indexed | 3.289 | 2.922 | 4.949 | 0.926 | 2.198 | 5.824 | +10.1% | 1.00× |
| 1,000 | mongodb | indexed | 3.360 | 3.036 | 5.004 | 0.881 | 2.182 | 5.090 | +17.2% | 1.00× |
| 10,000 | mariadb | baseline | 26.247 | 25.255 | 35.324 | 4.607 | 19.603 | 41.090 | +0.0% | 9.52× |
| 10,000 | mongodb | baseline | 22.940 | 22.943 | 28.878 | 2.999 | 18.474 | 29.865 | +0.0% | 8.86× |
| 10,000 | mariadb | indexed | 31.836 | 28.685 | 46.318 | 6.808 | 22.532 | 46.382 | +13.6% | 9.82× |
| 10,000 | mongodb | indexed | 32.203 | 31.087 | 48.291 | 7.664 | 20.503 | 49.711 | +35.5% | 10.24× |
| 100,000 | mariadb | baseline | 201.429 | 184.468 | 323.211 | 45.414 | 167.531 | 337.898 | +0.0% | 69.52× |
| 100,000 | mongodb | baseline | 165.401 | 157.905 | 198.406 | 44.780 | 130.246 | 384.807 | +0.0% | 60.97× |
| 100,000 | mariadb | indexed | 173.693 | 168.190 | 221.532 | 24.414 | 139.296 | 244.747 | -8.8% | 57.55× |
| 100,000 | mongodb | indexed | 163.090 | 155.401 | 216.824 | 26.745 | 124.596 | 252.203 | -1.6% | 51.19× |

P95 uses nearest rank: sort 30 samples and take rank ceil(0.95 × 30) = 29 (one-based). Standard deviation uses n−1. Index change is (indexed median / baseline median − 1) × 100; negative means faster. Scale is each median divided by the corresponding 1,000-record median.

## Execution-plan and storage summary

| Records | DBMS | Phase | Access | Index used | Rows/docs examined | Keys examined | Explain time ms | Data bytes | Data measure | Allocated bytes | Index bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | mariadb | baseline | ALL, ref | none, PRIMARY | 1000, 832 | Unavailable | 1.562789227 | 65536 | MariaDB DATA_LENGTH allocated bytes | Unavailable | 0 |
| 1,000 | mongodb | baseline | COLLSCAN | none | 1000 | 0 | 1 | 136560 | MongoDB size logical bytes | 4096 | 4096 |
| 1,000 | mariadb | indexed | range, ref | ix_bench_rating_feedb496f762, PRIMARY | 416, 832 | Unavailable | 1.686834266 | 114688 | MariaDB DATA_LENGTH allocated bytes | Unavailable | 65536 |
| 1,000 | mongodb | indexed | IXSCAN | ix_bench_run_rating_tags | 416 | 832 | 1 | 136560 | MongoDB size logical bytes | 4096 | 36864 |
| 10,000 | mariadb | baseline | ALL, ref | none, PRIMARY | 10000, 8144 | Unavailable | 29.41772458 | 32768 | MariaDB DATA_LENGTH allocated bytes | Unavailable | 0 |
| 10,000 | mongodb | baseline | COLLSCAN | none | 10000 | 0 | 21 | 1366279 | MongoDB size logical bytes | 4096 | 4096 |
| 10,000 | mariadb | indexed | range, ref | ix_bench_rating_95d9edabc2db, PRIMARY | 4072, 8144 | Unavailable | 23.81814876 | 1605632 | MariaDB DATA_LENGTH allocated bytes | Unavailable | 491520 |
| 10,000 | mongodb | indexed | IXSCAN | ix_bench_run_rating_tags | 4072 | 8144 | 28 | 1366279 | MongoDB size logical bytes | 4096 | 188416 |
| 100,000 | mariadb | baseline | ALL, ref | none, PRIMARY | 100000, 80094 | Unavailable | 415.8983046 | 22134784 | MariaDB DATA_LENGTH allocated bytes | Unavailable | 0 |
| 100,000 | mongodb | baseline | COLLSCAN | none | 100000 | 0 | 376 | 13662632 | MongoDB size logical bytes | 4096 | 4096 |
| 100,000 | mariadb | indexed | range, ref | ix_bench_rating_90f9bf902ae0, PRIMARY | 40047, 80094 | Unavailable | 171.9123823 | 22134784 | MariaDB DATA_LENGTH allocated bytes | Unavailable | 5783552 |
| 100,000 | mongodb | indexed | IXSCAN | ix_bench_run_rating_tags | 40047 | 80094 | 170 | 13662632 | MongoDB size logical bytes | 4096 | 1175552 |

MariaDB rows examined are per plan table (comma-separated), computed from `r_rows × r_loops` in `ANALYZE FORMAT=JSON`; traditional EXPLAIN estimates are in the plan-summary CSV. MariaDB does not report comparable keys-examined here. Its plan time is `query_block.r_total_time_ms` from one diagnostic execution. MongoDB document/key counts come from the cursor executionStats; its time is the final aggregation stage `executionTimeMillisEstimate` from one explain execution. Those diagnostic times have different instrumentation and are not the 30-sample client latencies. MariaDB DATA_LENGTH is server-reported allocated size for both benchmark tables, including clustered primary keys, and can lag recent inserts; INDEX_LENGTH excludes those clustered keys. MongoDB `size` is logical document bytes, whereas `storageSize` is allocated disk bytes. The server reported only 4 KiB allocated for the live 100,000-document collection while writes were still cached, so that figure is not a durable post-flush footprint. The two DBMS storage figures are not directly comparable.

## Method

The existing `scripts/benchmark.py` workload was extended. Seed 20261002 generated identical rating/tag records in 1,000-record batches. A separate Python loop calculated the reference tag counts for reviews rated 1–2. SQL stores tags in a normalized child table; MongoDB stores the same tags in an array. Both queries group and count the same tags. Every phase was compared with the reference before timing and after every timed query. Each phase used five untimed warm-ups and 30 measured repetitions, alternating SQL-first and MongoDB-first order. Baseline always preceded index creation. The MariaDB secondary index was `(run_id, rating, review_id)`; the MongoDB multikey index was `(run_id, rating, tags)`. The primary keys and MongoDB `_id` index remained in baseline. All benchmark objects had unique names and were removed after each size.

## Interpretation and limits

At 1,000 and 10,000 records, both added indexes increased median client latency. At 100,000, the MariaDB index reduced median latency while the MongoDB index had a small measured effect. Plans show that indexes reduced the records examined by the selective rating predicate, but index traversal, lookup and grouping costs remain. A single run per size, fixed baseline-before-index order, shared host activity, differing SQL/document layouts and caching limit causal or universal DBMS conclusions. The optional 1,000,000-record run was omitted because the Phase 4A host had about 1 GiB available RAM; the required 100,000-record level completed. No server settings changed.

## Reproduction and evidence

From the repository root, for each `N` in `1000 10000 100000`: `Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows N --repetitions 30`. Copy each reported JSON from `/code/evidence` with `docker compose cp app:/code/evidence/<filename> evidence/<filename>`. Then run `python scripts/report_benchmark.py`. Raw JSON contains all timings, orders, plans, storage, fingerprints and timestamps; CSV and 300-dpi PNG/SVG figures are in `evidence/`. All three runs report temporary-object cleanup and identical before/after operational fingerprints across 14 SQL tables and three MongoDB collections.
