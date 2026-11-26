# Phase 7B backup restoration rehearsal and production data preparation

Completed 2026-11-26 (Asia/Singapore). **Ready for review; no production cutover or Atlas synchronization was performed.** Reproduction and deployment-stage commands are in `docs/PHASE7B_BACKUP_RESTORATION.md`. The fresh archives and their manifest remain in `backups/`, which is excluded from Git and Docker build context. The three backup files have Windows ACL inheritance removed and only the current user SID has an explicit access entry. They are still plaintext at rest; an independently encrypted off-host copy is a deployment prerequisite.
The two existing local database containers were started for the rehearsal and stopped afterward, returning them to their prior idle state without deleting their persistent volumes.

## 1. Implemented and generated files

| File | Purpose |
| --- | --- |
| `scripts/phase7b_backup.py` | Streams a transaction-consistent MariaDB dump and MongoDB archive; records UTC times, size and SHA-256 without printing data or credentials. Restricts backup-file permissions. |
| `scripts/phase7b_snapshot.py` | Read-only table/collection counts, content fingerprints, schema, views, validators and indexes. |
| `scripts/phase7b_restore.py` | Restores both real archives into UUID-named disposable containers, tests SQL behaviour, and removes only its temporary containers/anonymous volumes and test credential file. |
| `scripts/phase7b_atlas_diff.py` | Read-only document-level local/Atlas comparison; reports only counts of matching, source-only, Atlas-only and conflicting documents. |
| `scripts/phase7b_verify.py` | Recomputes backup hashes and source/restore/Atlas evidence checks. |
| `deployment/restore_mariadb_backup.sh` | Prepared empty-target and SHA-256 guarded import for the future production MariaDB volume; not run on operational data. |
| `docs/PHASE7B_BACKUP_RESTORATION.md` | Reproducible backup, secure transfer, VPS restore, account rotation, Atlas cutover and failure-recovery procedure. |
| `evidence/phase7b_*.json` | Source before/after/final, restored SQL/Mongo, restore probes, Atlas differences and verification details. Contains hashes and schema metadata, no document text or account details. |

## 2. Fresh backups and source inventory

Backup ran 2026-11-25 **18:42:31 UTC** (2026-11-26 02:42:31 Singapore). MariaDB reported `11.4.13-MariaDB-ubu2404`; local MongoDB reported `8.0.34`; Atlas reported `8.0.39-patch-a3d00565977`. All 14 MariaDB tables were InnoDB. The dump completed with `--single-transaction --quick`; the MongoDB archive used `mongodump --archive --gzip`. Source content fingerprints were unchanged between the before and after snapshots.

| Archive in ignored `backups/` | Size | SHA-256 |
| --- | ---: | --- |
| `phase7b_mariadb_20261125T184231Z.sql` | 125,668 bytes | `11b9825bd21b279df8bb9fdd68220d6e2ecf87d1fd77e58687bf9c7ff7410331` |
| `phase7b_mongo_20261125T184231Z.archive.gz` | 98,907 bytes | `6c8f806e708e218ddfab15d78e3aa4b84c1853fed33639168e5d0b5493d186b4` |

MariaDB source counts: `branches` 5, `customers` 50, `users` 54, `menu_items` 20, `ingredients` 15, `recipe_components` 60, `branch_stock` 75, `orders` 200, `order_lines` 200, `stock_movements` 675, `stock_receipts` 75, `loyalty_transactions` 200, `stock_adjustments` 0 and `loyalty_adjustments` 1. MongoDB source counts: `reviews` 40, `profiles` 50 and `external_examples` 1,000. The Yelp collection has 1,000 distinct source-row keys. Exact full-record fingerprints and every schema/index definition are in the redacted JSON snapshots.

## 3. Restoration and preservation results

The MariaDB dump was imported into an isolated MariaDB 11.4 container and the MongoDB archive into an isolated MongoDB 8.0 container. This was a **real restore**, not a dry run. The final restore ran 2026-11-25 19:00:21–19:00:39 UTC. Temporary containers and their anonymous volumes were removed after the checks; the operational Compose volumes were not removed.

All 14 restored SQL tables matched source row counts, complete-record hashes, primary keys, foreign keys, unique constraints, checks, columns, secondary indexes and pre-probe auto-increment metadata. Both view definitions matched and were executable (`v_branch_sales`: 5 rows; `v_item_sales`: 20 rows). A branch ranking query returned 5 rows. In the restored copy, an auto-increment insert generated ID 6 after the original maximum ID 5, then was rolled back. Deliberately invalid foreign-key, check and unique inserts were each rejected. The backup's views required the original application definer account; creating the same account in the isolated container made them executable. The production Compose configuration already creates that account on a fresh volume.

All three restored MongoDB collection counts, canonical BSON-aware fingerprints, validators and index definitions matched the source. This verifies preserved `_id` values, timestamps, nested fields and BSON types through full-document fingerprint equality. All 1,000 Yelp examples were restored without duplicate source-row keys.

The Atlas read-only comparison at 2026-11-25 19:00:47 UTC found **zero** local-only, Atlas-only or same-ID conflicting documents: 40/40 reviews, 50/50 profiles and 1,000/1,000 external examples matched. Both local and Atlas content/schema snapshots remained stable during the comparison. This is a point-in-time result; final cutover requires another comparison after local writes stop.

`scripts/phase7b_verify.py` passed **145/145** recomputed checks, including archive SHA-256 values, all table/collection fingerprints and metadata, a final post-rehearsal operational preservation snapshot, InnoDB engines, SQL behaviour probes, Yelp count/uniqueness, and the read-only Atlas audit. `bash -n` and the invalid-argument guard passed for the prepared VPS restore script. The Windows ACL helper was tested on a disposable file; all three retained backup files had zero non-owner explicit ACL entries. Python compilation and `git diff --check` passed. A scan of Phase 7B evidence and documentation found zero URI or known demo-credential patterns.

## 4. Discrepancies, limitations and approval status

The first rehearsal attempts exposed a Windows CRLF mismatch in the temporary MariaDB password fixture, then a missing SQL view definer in the isolated container. Both were corrected **in the rehearsal script**; the final restore and all checks passed. No source or Atlas document was changed during those attempts. The restored application user was configured with the same account name as the source view definer. A Windows path separator issue in disposable snapshot filenames was corrected and the stray files removed.

The local MongoDB server is standalone, so `mongodump` does not provide a multi-collection transaction snapshot. Application writes were quiescent and before/after full-record fingerprints matched; future cutover must explicitly stop writes and take new backups. The archives are access-restricted and Git/Docker-ignored but not encrypted at rest; they must be encrypted for off-host retention and kept out of shared evidence. The VPS import script has syntax and guard preparation only; no VPS, production persistent volume, firewall, TLS endpoint, account password rotation or production restore was tested in this phase. Atlas and local data can diverge after this audit.

**Ready for approval of Phase 7B preparation.** The next authorized stage must take a fresh quiesced backup, verify the VPS restore against it, re-audit Atlas, rotate inherited demonstration credentials on the isolated production copy and only then admit public traffic. No commit or push occurred.
