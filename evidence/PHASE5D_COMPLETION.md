# Phase 5D: local MongoDB versus Atlas performance

Measured 2026-11-25T16:24:39.058719+00:00 through 2026-11-25T16:32:45.066546+00:00 UTC in one Docker app client environment. This phase has 44 statistical rows and 1,320 timed observations. Five untimed warm-ups preceded 30 measurements per configuration. Both targets used identical fixture documents and query definitions; alternating order reduced fixed-order effects.

## Configuration

| Property | Local MongoDB | Atlas |
| --- | --- | --- |
| Server version | 8.0.34 | 8.0.39-patch-a3d00565977 |
| Deployment | Docker local standalone | Free/M0 shared 3-node replica set (user-supplied) |
| Region | Same Docker host as client | AWS ap-southeast-1 (user-supplied) |
| Application DB allocated storage + indexes at baseline | 450,560 bytes | 884,736 bytes |
| ServerStatus | available | unavailable to application user |
| executionStats explain | True | True |

The Atlas 512 MiB allowance is the Free tier limit, not a measured free-space reading. `dbStats` covers the authorised application database; cluster-wide utilisation and Atlas UI monitoring series were unavailable to this database user. Atlas storage engine could not be read through `serverStatus`; local reported WiredTiger. The same Python 3.12.16/PyMongo 4.19.0 process, container limits and local MariaDB served both targets. The client physical location was not measured; its configured timezone alone does not establish network distance. Full client configuration and collection storage appear in `evidence/phase5d_config.json`.

## Representative operations

Median client-observed database latency (ms):

| Operation | Local | Atlas |
| --- | --- | --- |
| ping | 1.00 | 15.16 |
| create | 1.33 | 24.18 |
| read | 1.21 | 21.02 |
| update | 1.16 | 15.96 |
| delete | 1.36 | 28.55 |
| embedded reply | 1.37 | 21.35 |
| feedback aggregation | 2.82 | 15.35 |
| yelp sentiment themes | 57.44 | 94.80 |

Connection `ping` is reported separately. The database-client timings include PyMongo, communication, and result materialisation. Writes used each deployment’s default write concern; replication and shared-tier scheduling differ. The 1,000 genuine Yelp examples and 40 copied synthetic HawkerFlow feedback documents were read into matched temporary collections. All mutations targeted UUID-named fixtures.

## HTTP application endpoints

Median milliseconds from isolated loopback HTTP servers; backend timing is from request entry to response-start, whereas HTTP timing includes the full client response:

| Endpoint | Local backend | Atlas backend | Local HTTP | Atlas HTTP |
| --- | --- | --- | --- | --- |
| feedback | 10.95 | 32.42 | 13.16 | 34.66 |
| yelp | 53.79 | 71.66 | 56.09 | 73.51 |
| reviews | 15.99 | 65.04 | 18.68 | 67.28 |
| customer profile | 11.62 | 26.05 | 14.02 | 28.53 |

API responses were semantically equal after sorting unordered aggregation facets. Both backend servers used the same application code and local MariaDB. Timing instrumentation was enabled only on these temporary servers with `HF_BENCH_TIMING=1` and did not change the default app.

## Review-tag scalability

Median client-observed aggregation latency (ms):

| Documents | Index phase | Local | Atlas |
| --- | --- | --- | --- |
| 1,000 | baseline | 4.00 | 18.86 |
| 1,000 | indexed | 3.96 | 16.04 |
| 10,000 | baseline | 27.05 | 31.75 |
| 10,000 | indexed | 36.50 | 46.43 |
| 100,000 | baseline | 224.66 | 198.44 |
| 100,000 | indexed | 245.42 | 202.47 |

Indexed median change relative to baseline (negative means lower latency):

| Documents | Local | Atlas |
| --- | --- | --- |
| 1,000 | -0.9% | -15.0% |
| 10,000 | +34.9% | +46.2% |
| 100,000 | +9.2% | +2.0% |

Each size used the Phase 4B fixed seed and independent reference count, one temporary collection per target, five warm-ups and 30 measured repetitions per phase. Baseline retained `_id`; indexed added `(run_id, rating, tags)`. At 10,000 documents, the measured Atlas fixture used 704,512 allocated collection-and-index bytes after indexing; this supported the 100,000 attempt. The 100,000 indexed fixture used 6,787,072 bytes. Storage was checked every 10,000 inserted documents against an 80% stop threshold of the 512 MiB allowance. These database-level allocations are not a complete Atlas billing/storage metric.

## Plans, interpretation and limits

The raw JSON files contain MongoDB `explain` with `executionStats`; `evidence/phase5d_plan_summary.csv` extracts scan stages, index names, documents/keys examined and one explain execution time where reported. Server execution times are separate one-off explain observations, not 30-run latency averages. `evidence/phase5d_statistics.csv` includes mean, median, nearest-rank P95 (`ceil(0.95 × 30)` = observation 29), sample standard deviation (n−1), minimum and maximum for every target/layer; `evidence/phase5d_raw_measurements.csv` contains every timed sample.

Measured differences reflect network path, TLS/driver work, server version, replica-set write acknowledgement, cache state, shared-tier scheduling and local host load. They cannot be assigned exclusively to network distance. Indexing did not consistently reduce this aggregation latency, and neither deployment was faster for every workload or size. Tests ran sequentially for one client and one trial per configuration, so they do not establish concurrent throughput, cold-cache behavior or statistical significance across days.

## Preservation and verification

All temporary collections were dropped. Exact fingerprints of all three operational collections matched Phase 5C before and after every run on both targets. A separate final read-only audit (`phase5d_final_mongo.json`) again found local/Atlas equality at 40 reviews, 50 profiles and 1,000 external examples, with matching validators and indexes. The MariaDB and local MongoDB preservation audit (`phase5d_final_local.json`) found all 14 MariaDB tables and all three local MongoDB collections unchanged against the Phase 4C baseline. The default app fallback check (`phase5d_fallback.json`) passed with 40 local reviews. `phase5d_verification.json` records the independent report checks.

The first operation attempt stopped at API equality comparison because unordered aggregation facet arrays appeared in different orders. It cleaned up its fixtures and preserved operational fingerprints. The comparison was corrected to sort facet members semantically; the complete rerun passed. This was a test-harness issue, not an application regression. Local MongoDB remains the default application database. No Atlas purchase, configuration change, or operational write was made.

## Reproduction and artifacts

Run `scripts/benchmark_local_atlas.py` with the opt-in Compose override and `--mode config`, `--mode operations`, or `--mode scale --rows {1000,10000,100000}`; exact PowerShell commands are in `docs/ATLAS_PERFORMANCE_EVALUATION.md`. Generate tables/charts with `python scripts/report_local_atlas.py`. Raw JSON: `phase5d_config.json`, `phase5d_operations.json`, and `phase5d_scale_{1000,10000,100000}.json`. Charts: `phase5d_{operations,api,scalability}.{png,svg}` at 300 DPI for PNG, editable SVG.
