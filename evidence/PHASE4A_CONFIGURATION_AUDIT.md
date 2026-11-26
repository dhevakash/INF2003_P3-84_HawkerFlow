# Phase 4A configuration audit verification

Collected **2026-11-25 13:09:54 UTC** (21:09:54 Singapore time) from the running, existing Docker Compose stack. The collector executed read-only host/container metadata queries and database metadata/count queries. No benchmark, tuning, migration, seed, reset, or volume operation was run.

## Files generated

| File | Purpose |
| --- | --- |
| `scripts/host_configuration.ps1` | Windows host CPU, RAM, OS and workspace drive inventory |
| `scripts/collect_configuration_runtime.py` | Read-only app, MariaDB and MongoDB inspection inside the app container |
| `scripts/collect_configuration.py` | Reproducible collector and report renderer |
| `scripts/verify_configuration.py` | Artifact and preserved-count validation |
| `database/documentation/system_configuration.json` | Machine-readable complete observations, indexes and validators |
| `database/documentation/SYSTEM_CONFIGURATION.md` | Human-readable configuration report and method |
| `database/documentation/CONFIGURATION_SUMMARY_TABLES.md` | Report-ready summary tables |
| `evidence/phase4a-configuration-verification.json` | Machine-readable verification results |

## Actual results and tests

- `python scripts/collect_configuration.py` completed: 14 SQL tables, three MongoDB collections, three configuration artifacts.
- `python scripts/verify_configuration.py`: **9/9 checks passed**, including all 14 SQL and three MongoDB counts matching the Phase 3 preservation baseline. The collected external_examples count is **1,000**.
- `python -m py_compile scripts/collect_configuration.py scripts/collect_configuration_runtime.py scripts/verify_configuration.py`: passed.
- Inventory includes **44 MariaDB indexes, 25 foreign keys and 10 MongoDB indexes**, plus MongoDB validators. MariaDB is **11.4.13-MariaDB-ubu2404** using InnoDB; MongoDB is **8.0.34** using WiredTiger. These are observed server versions, not image-tag assumptions.
- A sensitive-pattern scan of all three configuration artifacts found no passwords, connection strings, JWT secrets or email addresses.

The script reads only selected configuration fields and aggregate counts; it never exports application records. The containers were stopped at the initial attempt and were started with `docker compose start`, preserving the existing containers and volumes. That first attempt wrote no artifacts.

## Remaining limitations

- Windows exposed the workspace disk's NVMe bus but not its physical media type.
- No explicit per-container CPU or memory limits were set, and cgroup v2 reports `max`. Docker Desktop VM-wide capacity was unavailable; host capacity must not be interpreted as container allocation.
- MariaDB `information_schema` reports per-table aggregate index bytes, not bytes for each individual index. InnoDB table storage figures are server-reported allocation metadata.
- Count equality supports preservation, but Phase 4A did not repeat the Phase 3 full-record hashes. No performance measurements were taken.

The configuration baseline is ready for approval for later performance experiment design. No changes were committed or pushed.
