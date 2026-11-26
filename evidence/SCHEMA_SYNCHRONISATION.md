# Phase 3 verification report: database schema synchronisation

Date: 25 November 2026. Status: ready for approval. No commit or push performed.

## 1. What was implemented

Backed up the existing MariaDB and MongoDB application databases while the app was
stopped. Inspected the full declared-versus-live schema discrepancy report. Applied
the existing guarded SQL migration 006, then synchronised MongoDB validators and
indexes through the authoritative initializer. Both operations completed again
without additional changes. The app was restarted; no database or Docker volume
was reset.

## 2. Files added or modified

| File | Purpose |
|---|---|
| `backups/phase3-2026-11-25/mariadb.sql` and `mongo.archive.gz` | Local ignored logical backups; contain application data, never commit |
| [.gitignore](../.gitignore) | Exclude the local backup directory |
| [before audit](../database/documentation/phase3-before-schema-audit.json) and [after audit](../database/documentation/phase3-after-schema-audit.json) | Complete observed SQL/MongoDB metadata snapshots |
| [before fingerprints](../database/documentation/phase3-before-records.json) and [preservation result](../database/documentation/phase3-preservation.json) | All-table/all-collection counts and content hashes |
| [backup manifest](../database/documentation/phase3-backup-manifest.json) | Sizes, hashes, source counts and dry-run result; no data rows |
| [workflow smoke](../database/documentation/phase3-workflow-smoke.json) | Actual live forecast and feedback responses |
| [backend test log](phase3-backend-tests.txt) | Full test output |
| [scripts/verify_schema_synchronisation.py](../scripts/verify_schema_synchronisation.py) | Read-only original-column and document preservation verifier |
| [scripts/verify_phase3_workflows.py](../scripts/verify_phase3_workflows.py) | Read-only live HTTP smoke checks |
| [scripts/audit_database_documentation.py](../scripts/audit_database_documentation.py) | Remove stale hard-coded missing-index statement |
| [docs/RELATIONAL_INDEXES.md](../docs/RELATIONAL_INDEXES.md) and [database/documentation/live_schema_audit.json](../database/documentation/live_schema_audit.json) | Refresh observed index and schema inventory |
| [docs/SCHEMA_SYNCHRONISATION.md](../docs/SCHEMA_SYNCHRONISATION.md), [docs/DATABASE_DESIGN.md](../docs/DATABASE_DESIGN.md), [docs/ADVANCED_QUERIES.md](../docs/ADVANCED_QUERIES.md), [README.md](../README.md) | Current schema status, method, limitations and navigation |

No application feature, model, migration source, existing account, order or review
document was edited for this phase. A dedicated `hawkerflow_phase3_test` database
was used for integration tests and left in place for review; no operational
database content was copied into it.

## 3. Tests performed and actual results

| Check | Actual result |
|---|---|
| Backup files | MariaDB dump 123,508 bytes, 14 table definitions; MongoDB archive 98,812 bytes with 40 reviews, 50 profiles, 1,000 Yelp examples; `mongorestore --dryRun` completed |
| MongoDB preflight | 0 documents invalid against each of the three authoritative validators |
| Migration 006 | First run: `applied`, all 14 existing tables preserved; second run: `already_applied` |
| MongoDB initializer | Two successful in-place runs |
| After schema audit | 0 SQL differences; all 3 validators match; 0 missing declared MongoDB indexes; 2 views present |
| Full backend suite, with real MariaDB/MongoDB and stock planning opt-ins | **433 passed, 43 skipped**, 0 failed, in 152.51 seconds; existing Starlette/httpx warning and read-only pytest cache warning |
| Live read-only HTTP smoke | Forecast HTTP 200, 75 items; HawkerFlow feedback HTTP 200, 40 reviews; Yelp HTTP 200, 1,000 rows evaluated |
| Final preservation | All original columns of 14 SQL tables and all documents in 3 MongoDB collections: counts and SHA-256 fingerprints unchanged; 0 unexpected columns, constraints or type differences; new historical-row fields have intended defaults |
| `git diff --check` | Passed |

The Python backend suite contains checkout and forecast tests on SQLite fixtures,
plus enabled real InnoDB checkout/stock tests in the dedicated test database.
It also covers MongoDB validator behavior in isolated test collections. No live
checkout was created in the operational database because that would alter its
historical records. The live endpoint smoke test confirmed that the migrated
forecast query and both feedback analytics routes execute successfully.

The first preservation-script runs exposed two script errors: treating SQLAlchemy
column objects as names, and comparing MariaDB's reflected `TINYINT` with the
model's `BOOL` spelling. Both were corrected. The final check passed and was
recorded; these failures did not change database records. The test wrapper's
PowerShell pipeline returned a nonzero status because Docker emitted progress on
stderr, although pytest itself completed with the passing summary above.

## 4. Evidence generated

- [Before schema audit](../database/documentation/phase3-before-schema-audit.json)
  and [after schema audit](../database/documentation/phase3-after-schema-audit.json).
- [Backup manifest](../database/documentation/phase3-backup-manifest.json) with
  SHA-256 hashes. The actual backups are excluded from Git.
- [Before fingerprints](../database/documentation/phase3-before-records.json) and
  [final preservation comparison](../database/documentation/phase3-preservation.json).
- [Full backend test output](phase3-backend-tests.txt) and
  [live workflow responses](../database/documentation/phase3-workflow-smoke.json).
- [Reproduction and recovery notes](../docs/SCHEMA_SYNCHRONISATION.md).

## 5. Remaining limitations or issues

- SQL and MongoDB have no distributed transaction. Their logical backups were
  produced while the app was stopped and the databases remained healthy; there
  is no point-in-time cross-database snapshot mechanism.
- The dump and archive were checked for size, hash and readable archive metadata;
  a full restore rehearsal was not performed. The backup files must be retained
  and protected as operational data.
- Audit equivalence covers declared constraints and indexes, plus SQL type/name
  checks. Index presence is not evidence of query-plan use or faster execution.
- The dedicated test database remains for inspection. Its records are isolated
  from the operational installation.

## 6. Approval readiness

Ready for approval. The schema now matches the authoritative declarations checked
by the audit. All pre-existing operational rows and documents were preserved.
No reset, volume deletion, commit or push occurred.
