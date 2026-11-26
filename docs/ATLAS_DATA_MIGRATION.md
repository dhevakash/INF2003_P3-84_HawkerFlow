# Phase 5B — MongoDB Atlas data migration

Executed 2026-11-25 (Asia/Singapore). The running app remains on local MongoDB. The source is the default Compose `mongo` service/database `hawkerflow_current`; Atlas uses the ignored `secrets/mongo_atlas_uri` file and the same database name. The script rejects any other source host or database to prevent an accidental reverse copy.

## Method and safety boundaries

The migration copies `reviews`, `profiles` and `external_examples` with PyMongo `insert_many`, retaining original `_id` values and the returned BSON types. It never upserts or replaces documents. It compares each document using sorted canonical Extended JSON, which includes BSON type tags, nested fields, timestamps and IDs; SHA-256 collection fingerprints are independent of iteration order. A destination document with an unknown ID or different content causes an abort. An interrupted run can insert only missing documents on retry. A second successful run must insert zero.

The authoritative validators and index definitions come from `app/nosql.py`. `initialize_mongo(destination, skip_unchanged_validators=True)` creates the three collections with strict/error validators and indexes on an empty target. On a repeat run it skips `collMod` when validators already match. If an existing target validator differs, the migration stops before copying data: [MongoDB requires the database-scoped `collMod` privilege](https://www.mongodb.com/docs/manual/reference/command/collmod/) to change it. Do not grant `atlasAdmin` or broad administrative access to work around that case. [The built-in `readWrite` role supports creating collections](https://www.mongodb.com/docs/manual/reference/method/db.createcollection/) and the required indexes on the selected database.

The write probe uses a UUID-named temporary collection and one document. It verifies create/read/delete/drop, then confirms the destination collection list is unchanged. It does not touch application collections. The backup and evidence directories are excluded from Git and Docker builds. Do not display, copy into logs or commit the Atlas URI or backup archive.

## Reproduce from the repository root

With Docker Compose's local services running and the Atlas secret prepared:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
New-Item -ItemType Directory -Force -Path backups | Out-Null
docker compose exec -T mongo mongodump --db hawkerflow_current --gzip --archive="/tmp/hf_phase5b_$stamp.archive.gz" --quiet
docker compose cp "mongo:/tmp/hf_phase5b_$stamp.archive.gz" "backups/phase5b_hawkerflow_current_$stamp.archive.gz"
docker compose exec -T mongo rm -f "/tmp/hf_phase5b_$stamp.archive.gz"
Get-FileHash "backups/phase5b_hawkerflow_current_$stamp.archive.gz" -Algorithm SHA256
```

Validate the archive without restoring data, then remove only the temporary verification copy:

```powershell
docker compose cp "backups/phase5b_hawkerflow_current_$stamp.archive.gz" "mongo:/tmp/hf_phase5b_verify_$stamp.archive.gz"
docker compose exec -T mongo mongorestore --dryRun --gzip --archive="/tmp/hf_phase5b_verify_$stamp.archive.gz"
docker compose exec -T mongo rm -f "/tmp/hf_phase5b_verify_$stamp.archive.gz"
```

Keep the local archive as a fallback. The exact archive used in this run is named in `evidence/PHASE5B_MIGRATION.md`.

Set `$backup` to that archive path and run each mode in order. Each command creates a disposable app container, mounts the workspace, and leaves the running app unchanged:

```powershell
$backup = 'backups/phase5b_hawkerflow_current_20261125_234813.archive.gz'
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode audit --output evidence/phase5b_before.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode probe --backup $backup --output evidence/phase5b_write_probe.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode migrate --backup $backup --output evidence/phase5b_migration.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode migrate --backup $backup --output evidence/phase5b_idempotency.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode verify --output evidence/phase5b_final_verify.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.verify_phase5b_operational --baseline evidence/phase4c_raw_hf_perf_2e5752c29707.json --output evidence/phase5b_operational_preservation.json
python scripts/verify_phase5b_evidence.py
```

Stop if any command exits nonzero; inspect only the redacted `error` code/type in its JSON output. Never paste a raw driver exception or URI into documentation. `audit` and `verify` are read-only. `probe` writes and removes only its temporary collection. `migrate` creates target collections/indexes and inserts missing source documents. It does not modify local MongoDB or MariaDB.

## Evidence and interpretation

The JSON snapshots record exact counts, canonical document fingerprints, validator hashes/matches, index names/key order/options, and collection/index sizes where available. Storage sizes are implementation-specific and are **not** expected to match across local WiredTiger and Atlas; logical document `size`, counts and content fingerprints are compared separately. The final verification also records Yelp source-label, ground-truth and prediction distributions plus distinct source-row count without review text. `evidence/PHASE5B_MIGRATION.md` gives actual results and limitations. The local backup remains available; the application connection is not changed in this phase.
