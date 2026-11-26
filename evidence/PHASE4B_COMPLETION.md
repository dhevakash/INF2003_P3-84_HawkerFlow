# Phase 4B performance evaluation completion

The matched review-tag aggregation benchmark completed on **2026-11-25** using the Phase 4A configuration baseline. It evaluated **1,000, 10,000 and 100,000 generated reviews** in MariaDB and MongoDB, before and after workload-specific secondary indexes. Each of the 12 configurations has **30 measured client-latency samples** and five separate warm-ups. The total is **360 raw samples**. No operational tables, collections, indexes or server settings were changed.

## Files added or modified

| File | Purpose |
| --- | --- |
| `scripts/benchmark.py` | Extended existing matched workload, streaming fixture loading, timing, plans, storage and fingerprint checks |
| `scripts/report_benchmark.py` | Reproducible CSV, Markdown and chart generation |
| `scripts/verify_benchmark.py` | Independent reference and artifact verification |
| `docs/TESTING.md` | Current benchmark commands |
| `database/documentation/PERFORMANCE_EVALUATION.md` | Complete methods, statistics, plans, interpretation and limits |
| `evidence/benchmark_1000_feedb496f76243dba06db2efedbad381.json` | 1,000-record raw measurements, plans and fingerprints |
| `evidence/benchmark_10000_95d9edabc2db409ea17821a06a229ddc.json` | 10,000-record raw measurements, plans and fingerprints |
| `evidence/benchmark_100000_90f9bf902ae040758eb6628587b835ab.json` | 100,000-record raw measurements, plans and fingerprints |
| `evidence/phase4b_raw_measurements.csv` | 360 individual measured latencies |
| `evidence/phase4b_statistics.csv` | 12 statistical summary rows |
| `evidence/phase4b_plan_summary.csv` | 12 execution-plan and storage summary rows |
| `evidence/phase4b_scalability.png` / `.svg` | 3,300 × 1,800 pixel, 300-dpi PNG and editable vector chart |
| `evidence/phase4b_index_effect.png` / `.svg` | 3,900 × 1,710 pixel, 300-dpi PNG and editable vector chart |
| `evidence/phase4b_verification.json` | Machine-readable integrity checks |

## Actual measured medians

| Reviews | MariaDB baseline | MariaDB indexed | MongoDB baseline | MongoDB indexed |
| ---: | ---: | ---: | ---: | ---: |
| 1,000 | 2.653 ms | 2.922 ms | 2.590 ms | 3.036 ms |
| 10,000 | 25.255 ms | 28.685 ms | 22.943 ms | 31.087 ms |
| 100,000 | 184.468 ms | 168.190 ms | 157.905 ms | 155.401 ms |

These are client-observed latencies. The full report has mean, P95, sample standard deviation, minimum, maximum, index percentage change and scale factors. Database execution times are separately labeled as single diagnostic EXPLAIN/ANALYZE observations, not interchangeable with client samples.

## Tests and preservation evidence

- `python scripts/verify_benchmark.py`: **13/13 checks passed**, including independently regenerated reference answers, every timed answer, 30 samples per configuration, alternating measured order, recomputed statistics, all plan and storage artifacts, sensitive-pattern screening, cleanup and preservation.
- `python -m py_compile scripts/benchmark.py scripts/report_benchmark.py scripts/verify_benchmark.py`: passed.
- Live post-run inspection: **zero** `bench_*` MariaDB tables and **zero** `bench_*` MongoDB collections.
- Each run's before/after SHA-256 fingerprints matched across all **14 operational SQL tables and three application MongoDB collections**. Counts also match the Phase 4A configuration baseline; the three runs' starting fingerprints agree.
- Both PNG graphs were visually inspected at high resolution and have readable labels and logarithmic axes. SVG versions retain editable vector content.

## Reproduction

From the repository root in PowerShell, with the existing Compose stack running:

```powershell
Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows 1000 --repetitions 30
Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows 10000 --repetitions 30
Get-Content scripts/benchmark.py -Raw | docker compose exec -T app python - --rows 100000 --repetitions 30
```

Copy each reported `/code/evidence/benchmark_*.json` from the app container to `evidence/` with `docker compose cp`, then run `python scripts/report_benchmark.py` and `python scripts/verify_benchmark.py`. Every raw JSON includes its exact start/completion timestamps, seed, warm-ups, query definitions, input size, execution order, individual samples, plans and storage readings. Each run creates and drops only its own UUID-named temporary tables and collection.

## Limitations and approval status

The optional 1,000,000-record size was omitted because the Phase 4A host reported about 1 GiB available RAM. Baseline always ran before index creation, and each size was measured in one run on a shared host; cache state and background activity may affect differences. SQL normalized tags and MongoDB arrays have different physical layouts. The benchmark supports conclusions for this workload and environment only. The observed MongoDB `storageSize` during active writes was only 4 KiB even at 100,000 records, so the full report uses logical `size` separately and does not treat that allocation reading as a durable footprint.

**Ready for approval.** No commit or push was made.
