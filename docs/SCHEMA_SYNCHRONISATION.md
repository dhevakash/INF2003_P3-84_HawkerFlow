# Phase 3 schema synchronisation

This record describes the migration of the existing local HawkerFlow installation
on 25 November 2026. It is not an instruction to recreate the databases.

The authoritative SQL schema is `app/models.py`, with migration
`database/migrations/006_stock_planning.py` providing the outstanding compatible
changes. MongoDB validators and indexes are declared in `app/nosql.py` and applied
by `initialize_mongo()`. The [before audit](../database/documentation/phase3-before-schema-audit.json)
and [after audit](../database/documentation/phase3-after-schema-audit.json) contain
the actual metadata observed on this installation.

## Change sequence and safeguards

1. Run the read-only schema auditor and capture full-record fingerprints of every
   operational SQL table and all three MongoDB collections.
2. Stop only the application container, leaving MariaDB, MongoDB and their volumes
   running. Create a MariaDB logical dump with `--single-transaction`, routines,
   events and triggers; create a compressed MongoDB archive of the application
   database. Copy both into `backups/phase3-2026-11-25/`, which Git ignores.
   The [backup manifest](../database/documentation/phase3-backup-manifest.json)
   records file sizes, SHA-256 hashes and archive counts. `mongorestore --dryRun`
   accepted the archive; the SQL dump contains 14 `CREATE TABLE` statements.
3. Check all existing MongoDB documents against the new source validators before
   `collMod`. All 40 reviews, 50 profiles and 1,000 external examples conformed.
4. Run migration 006 with its explicit live-database guard while the app is stopped.
   It adds the missing stock/receipt fields, reorder CHECK and unique receipt retry
   key. The script locks its work, checks existing column type/nullability, and
   fingerprints every pre-existing column before and after. It returned `applied`
   and `all_existing_rows_preserved: true`; a second run returned `already_applied`.
5. Call `initialize_mongo()` from the current source. Existing collections receive
   in-place validators via `collMod`; declared indexes are ensured. A second call
   completed successfully. No review or Yelp prediction was recalculated.
6. Run the same read-only audit, then test real schema-dependent workflows. Compare
   each original SQL column and every original MongoDB document to the before-state
   fingerprints. Newly added columns are checked separately because `SELECT *`
   fingerprints necessarily change when a column is added.

No database or volume was reset. The backup files contain application data and must
be kept outside version control. Nothing in the manifest contains row values,
connection strings, credentials, passwords or tokens.

## Actual schema result

| Before | After |
|---|---|
| `branch_stock.reorder_level` and `ck_stock_reorder_level` absent | Present |
| Four `stock_receipts` fields and unique `request_key` absent | Present |
| Reviews validator lacked `sentiment_analysis` | Matches source validator |
| Review indexes `ix_review_sentiment_time` and `ix_review_pages` absent | Both present |
| Profiles and external_examples matched | Still match |

After the change, the audit reports **zero declared SQL differences** across 14
tables and two views. All three MongoDB validators match the source definitions;
there are zero missing declared indexes. A separate preservation check found zero
unexpected SQL columns or constraints and zero type differences after normalising MariaDB's
`NUMERIC`/`DECIMAL` and `BOOL`/`TINYINT` spellings. It does not equate ORM defaults
with SQL defaults: the migration deliberately supplies database defaults so old
rows remain valid. Existing `branch_stock` rows have reorder level zero, and old
receipts have an empty reference and NULL retry/balance fields.

The after audit compares declared keys, CHECKs, nullability, column presence and
MongoDB validator/index declarations. Engine-generated foreign-key index names can
vary. It does not prove that every index is selected by a query plan or establish
benchmark performance.

## Verification and reproducibility

The [verification report](../evidence/SCHEMA_SYNCHRONISATION.md) records actual
test counts, live endpoint responses, backup hashes and preservation results.
The read-only checks can be repeated against the current installation:

```powershell
docker compose exec -T app python scripts/audit_database_documentation.py
docker compose exec -T app python scripts/verify_phase3_workflows.py
docker compose run --rm --no-deps -v "${PWD}:/code" app python scripts/verify_schema_synchronisation.py
```

The preservation verifier needs the saved before snapshots under
`database/documentation/`. The auditor writes the current audit; copy it to a new
dated path if an earlier audit must be retained. Migration 006 and MongoDB
initialization are restartable, but they are schema-writing operations and should
only be repeated with a current backup and a verified target database. MariaDB DDL
can commit implicitly; the backups are the recovery path if an unexpected failure
occurs. The application container was restarted after synchronisation.
