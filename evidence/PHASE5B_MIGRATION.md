# Phase 5B — MongoDB Atlas data migration verification

Completed 2026-11-25 15:56 UTC. **Ready for approval.** The running application still uses local MongoDB. Reproduction steps are in `docs/ATLAS_DATA_MIGRATION.md`; raw machine-readable snapshots are listed below. All URI and backup paths are ignored by Git. No credential, review text, account detail or connection string is included in this report or the JSON evidence.

## 1. What was implemented

Created an insert-only, repeatable PyMongo migration for `reviews`, `profiles` and `external_examples`. It retains native BSON values and original `_id` values, refuses unrelated/conflicting destination documents, and fingerprints sorted canonical Extended JSON including BSON type tags. It uses the authoritative validators and indexes from `app/nosql.py`. An unchanged existing validator is skipped, avoiding a needless `collMod`; no additional Atlas privilege was required. The local database remains the fallback.

## 2. Files added or modified

- Added `scripts/migrate_mongo_atlas.py`, `scripts/verify_phase5b_operational.py`, `scripts/verify_phase5b_evidence.py`, `tests/test_atlas_migration.py`, `docs/ATLAS_DATA_MIGRATION.md` and this report.
- Modified `app/nosql.py` to let its existing initializer accept an explicit database and skip unchanged validators for the migration; the default application/CLI path remains unchanged.
- Modified `database/nosql/README.md` to link the procedure and `.dockerignore` to exclude sensitive `backups/` from image builds.
- Created an ignored local `mongodump` archive and ignored JSON evidence files. No application functionality was redeployed or switched.

## 3. Tests performed and actual results

| Check | Actual result |
|---|---|
| Local backup | `mongodump` completed for `hawkerflow_current`. Archive `phase5b_hawkerflow_current_20261125_234813.archive.gz` is 98,957 bytes; SHA-256 `376fcfbaadaaf8e2dfd27aabb6c4e94fcc55c3ee0ac09fefe7ba4cc8cb0d71ef`. `mongorestore --dryRun` exited 0; no restore was performed. |
| Before-write audit | Local MongoDB 8.0.34 had exactly the three target collections, with 40 reviews, 50 profiles and 1,000 external examples; Atlas MongoDB 8.0.39 had zero collections. Local validators matched the authoritative definitions. |
| Isolated Atlas write test | Temporary collection/document create, read, delete and drop all passed. Atlas collection list was empty both before and after the probe. |
| First migration | Inserted 40 reviews, 50 profiles and 1,000 external examples, with majority-acknowledged document writes. No source document changed. |
| Idempotency rerun | Inserted **zero** documents; destination counts, fingerprints, validators and indexes stayed the same. |
| Final independent comparison | Source and Atlas counts, SHA-256 content fingerprints, validator hashes and index definitions (name, key order and relevant options) matched for all three collections. All destination validators match `app/nosql.py`. |
| Operational preservation | Content fingerprints of all **14 MariaDB tables** and all **3 local MongoDB collections** match the Phase 4C operational baseline. |
| Targeted tests and local app | **20 passed, 3 skipped**, one existing Starlette/httpx deprecation warning. Local API health HTTP 200; running app still points to local MongoDB. |
| Evidence verifier | **13/13 checks passed**, recomputed from the saved JSON and backup archive. |

### Before-and-after statistics

| Collection | Local before | Atlas before | Atlas after | Atlas indexes | Final Atlas logical size | Final Atlas storage / index storage |
|---|---:|---:|---:|---:|---:|---:|
| `reviews` | 40 | 0 | 40 | 6 | 18,264 B | 20,480 / 122,880 B |
| `profiles` | 50 | 0 | 50 | 2 | 4,900 B | 20,480 / 40,960 B |
| `external_examples` | 1,000 | 0 | 1,000 | 2 | 320,075 B | 176,128 / 126,976 B |

Storage figures are actual `collStats` readings at final verification, not estimates. They changed between the immediate post-copy and final snapshot; allocation and compression are not used to infer document equivalence. The source was standalone MongoDB 8.0.34; Atlas reported a replica set on MongoDB 8.0.39 with a verified TLS connection. The user-reported AWS Singapore placement and storage allowance were not independently measured by this script.

The Yelp collection has **1,000 distinct `(source, source_row)` pairs**, all labelled `UCI_YELP`. Ground-truth counts are 500 negative (`0`) and 500 positive (`1`). Preserved VADER prediction counts are 250 negative, 245 neutral and 505 positive. Source and Atlas fingerprints match across the complete documents, including review timestamps, nested replies, predictions, labels and IDs. All three unique application indexes and all other source indexes match Atlas by name, key order and relevant options. See the JSON evidence for each collection's full SHA-256 fingerprint and validator comparison.

## 4. Evidence generated

| File | Purpose |
|---|---|
| `backups/phase5b_hawkerflow_current_20261125_234813.archive.gz` | Retained local fallback archive; ignored by Git and Docker builds. |
| `evidence/phase5b_before.json` | Source and empty Atlas configurations and statistics before writes. |
| `evidence/phase5b_write_probe.json` | Isolated temporary write/read/delete/drop verification. |
| `evidence/phase5b_migration.json` | First copy, before/after statistics and content/schema/index comparison. |
| `evidence/phase5b_idempotency.json` | Zero-insert rerun and unchanged destination verification. |
| `evidence/phase5b_final_verify.json` | Final read-only comparison and Yelp distributions. |
| `evidence/phase5b_operational_preservation.json` | Local MariaDB and MongoDB content-fingerprint comparison. |
| `evidence/phase5b_verification.json` | Recomputed completion checks; 13/13 passed. |

## 5. Remaining limitations or issues

The backup passed archive parsing by `mongorestore --dryRun`, but was not restored into a separate database. The running API has not been exercised against Atlas because switching it is outside Phase 5B. The local source remains live; any new local writes after the final snapshot require a repeat, conflict-checked sync before a future cutover. The three skipped targeted tests require separate integration fixtures. `collMod` was not needed; a future validator mismatch would require the database-scoped `collMod` privilege and a separate review.

## 6. Approval status

**Ready for approval.** No data was deleted or reset, no Docker volume was removed, no benchmark or paid resource was used, and nothing was committed or pushed. Atlas has the copied data; the application continues using the preserved local database.
