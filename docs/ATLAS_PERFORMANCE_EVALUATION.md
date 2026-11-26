# Phase 5D reproducible local–Atlas benchmark

The default `compose.yaml` application remains on local MongoDB. Benchmark commands use `compose.atlas.yaml` only for a disposable Python client container. It reads the ignored Atlas URI file through `MONGO_URI_FILE`; the script constructs a second client for `mongodb://mongo:27017`. Both clients, both temporary HTTP backend processes and all timing calls run in that same Docker client environment. No URI, password, token, account identity or review text is written to evidence.

The test creates only UUID-named `hf5d_` collections inside the authorised `hawkerflow_current` database on each MongoDB deployment. Operational `reviews`, `profiles` and `external_examples` are read for a matched fixture and fingerprinted before and after. Writes, including CRUD and embedded reply insertion, affect only temporary collections. The app's normal configuration and MariaDB remain unchanged.

Run from the repository root in PowerShell after completing Phase 5C and verifying local/Atlas consistency:

```powershell
docker compose -f compose.yaml -f compose.atlas.yaml run --rm --no-deps -v "${PWD}:/code" app python -m scripts.benchmark_local_atlas --mode config --output evidence/phase5d_config.json
docker compose -f compose.yaml -f compose.atlas.yaml run --rm --no-deps -v "${PWD}:/code" app python -m scripts.benchmark_local_atlas --mode operations --output evidence/phase5d_operations.json
docker compose -f compose.yaml -f compose.atlas.yaml run --rm --no-deps -v "${PWD}:/code" app python -m scripts.benchmark_local_atlas --mode scale --rows 1000 --output evidence/phase5d_scale_1000.json
docker compose -f compose.yaml -f compose.atlas.yaml run --rm --no-deps -v "${PWD}:/code" app python -m scripts.benchmark_local_atlas --mode scale --rows 10000 --output evidence/phase5d_scale_10000.json
```

Check the 10,000-row `phases.indexed.storage.atlas` allocation, current `dbStats` and local memory before the optional 100,000-row run. This phase observed 704,512 bytes of Atlas fixture collection/index allocation at 10,000, then ran 100,000 successfully. The script checks measured Atlas application-database allocation every 10,000 inserts and aborts above 80% of the 512 MiB allowance. These readings do not substitute for the Atlas project-level storage gauge. If storage metrics are unavailable, or a rate/resource limit occurs, skip the optional size and report the absence; do not infer a result. The actual completed run can be reproduced with:

```powershell
docker compose -f compose.yaml -f compose.atlas.yaml run --rm --no-deps -v "${PWD}:/code" app python -m scripts.benchmark_local_atlas --mode scale --rows 100000 --output evidence/phase5d_scale_100000.json
python scripts/report_local_atlas.py
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode verify --output evidence/phase5d_final_mongo.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.verify_phase5b_operational --baseline evidence/phase4c_raw_hf_perf_2e5752c29707.json --output evidence/phase5d_final_local.json
docker exec inf2003_p3-84_hawkerflow-app-1 python -m scripts.verify_phase5c_fallback --output /tmp/phase5d_fallback.json
docker cp inf2003_p3-84_hawkerflow-app-1:/tmp/phase5d_fallback.json evidence/phase5d_fallback.json
```

`scripts/report_local_atlas.py` requires the host's Matplotlib installation. It independently recomputes every statistic and checks all 30 samples, fixture cleanup, Phase 5C operational fingerprints and plan availability. It generates `evidence/phase5d_raw_measurements.csv`, `phase5d_statistics.csv`, `phase5d_plan_summary.csv`, three 300-DPI PNG and matching editable SVG charts, `phase5d_verification.json` and `PHASE5D_COMPLETION.md`.

The fixed generation seed is `20261002`, inherited from Phase 4B. Review-tag inputs use the same 1–5 rating, two sampled tags and `rating <= 2` pipeline on both targets. Baseline has only `_id`; the indexed phase adds `(run_id, rating, tags)`. Each operation/phase/target has five untimed warm-ups and 30 measured calls, alternating target order each iteration. P95 is the nearest-rank 29th sorted observation of 30. Standard deviation uses n−1. The script verifies every aggregation against an independently calculated tag count. It collects `executionStats` with separate, single explain calls; those times are not substituted for client-observed latency.

For representative operations, both temporary databases receive identical copies of 40 HawkerFlow synthetic operational reviews and 1,000 genuine Yelp examples. The Yelp and HawkerFlow datasets remain separate collections. Direct operations record PyMongo client-observed latency, including driver and communication. The temporary API servers reuse the Phase 4C `Server-Timing` ASGI wrapper. Its backend duration runs from request entry to response-start; the HTTP client duration includes the full loopback request and response. Neither is a database server time. `ping` is timed separately from CRUD and analytical operations.

The Atlas Free tier is a shared environment. [MongoDB's Free cluster documentation](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/) describes the tier and replication limits; [Atlas cluster comparison](https://www.mongodb.com/docs/atlas/manage-clusters/) lists the 512 MB data-plus-index allowance and limited metrics. This project's AWS Singapore region and 3-node configuration came from the user's Phase 5A cluster setup; the application database user could read `dbStats` and `explain`, but could not read `serverStatus` or project-wide monitoring. The resulting performance observations do not isolate network distance, server version, cache behavior, shared-tier load or write acknowledgement as a sole cause.

If a run fails, its JSON records only the exception type and any completed measurements. The script attempts to drop its exact UUID-named temporary collections in `finally`. Inspect the recorded `cleanup` flags and query for `hf5d_` names before rerunning; never clear the operational collections or database volume. The completed Phase 5D runs all passed cleanup and preservation checks.
