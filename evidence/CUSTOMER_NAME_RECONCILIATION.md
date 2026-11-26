# Approved local customer-name reconciliation

Executed 2026-11-26 (Asia/Singapore) against the existing **local MariaDB** database. The user explicitly approved the name-only update after Phase 7B.1. Local MongoDB and Atlas were not written, Docker volumes were not reset, and the full seed was not run. No commit or push was made.

## Before, backup and application

The original `scripts.reconcile_demo_customer_names` dry run reported **50 eligible** numbered customers, **zero** skipped non-seed customers and `applied: False`. A full read-only schema/content snapshot was taken at **2026-11-26 02:45:32 UTC**. The per-row redacted audit found 50 numbered names and no customer display-name fields in actual `reviews`, `profiles` or `external_examples` documents.

Before the write, the existing Phase 7B backup script created a transaction-consistent MariaDB archive and MongoDB archive under Git-ignored `backups/`. Manifest `phase7b_manifest_20261126T024537Z.json` records the start and end at **02:45:37–02:45:40 UTC**. File sizes and verified SHA-256 values:

| Pre-change archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `phase7b_mariadb_20261126T024537Z.sql` | 125,668 | `1c2f320a045f6da2023a3f8326efe3932ca5e9a6ea2adc0c290cb950b9b032dd` |
| `phase7b_mongo_20261126T024537Z.archive.gz` | 98,900 | `e83ebda839c41955528219041ac46e9b73da769a77f8ac0e8b0b657cfca7dc1c` |

Both recorded hashes were recomputed from the actual archive files and matched. The backup helper restricts file access to the current Windows user and keeps archives out of Git/Docker build context. These archives contain account data and must remain private. They are rollback references, **not** the production source.

The approved `--apply` run reported **50 changes**, IDs 1–50. A second `--apply` run reported **zero changes**, confirming idempotency. No points or other customer fields were assigned by the script.

## After and preservation verification

The post-change full snapshot at **2026-11-26 02:47:07 UTC** and redacted per-row audit passed the following checks:

| Check | Actual result |
| --- | --- |
| SQL table content fingerprints | Only `customers` changed; other 13 tables identical. |
| SQL schema and indexes | All 14 table definitions matched before/after. |
| Customer rows | 50 before and after; all IDs matched. |
| Customer non-name columns | Per-ID SHA-256 of every non-name column matched for all 50 rows, covering email, birthday, points and active status. |
| Name mapping | 50 numbered placeholders became their corresponding current-seed fictional names; zero legacy names remain and zero unexpected name changes were found. |
| Login identities, orders, lines and loyalty ledgers | `users`, `orders`, `order_lines`, `loyalty_transactions` and `loyalty_adjustments` full-table fingerprints matched. |
| MongoDB | All three collection counts, document fingerprints, validators and indexes matched; 40 reviews, 50 profiles, 1,000 Yelp examples. No customer display-name fields were found in the documents, so no MongoDB update was needed. |
| Cross-database identifiers | SQL customer IDs, all order/ledger tables and all MongoDB documents were unchanged. |

The existing Chrome Admin session stayed authenticated after refresh. Opening **Customers** displayed the updated customer-management table, including ID 1 **Alicia Tan**, ID 2 **Marcus Lim** and ID 3 **Nur Aisyah**. Their points and login email columns remained visible with the original values. This was a real UI observation, not a generated screenshot. The UI read made no database write.

After verification, a fresh post-change backup was created at **02:48:39–02:48:40 UTC**. Manifest `phase7b_manifest_20261126T024839Z.json` has recomputed matching SHA-256 values:

| Post-change archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `phase7b_mariadb_20261126T024839Z.sql` | 125,645 | `a1418b0dea547de02b72782310c0fa004c86124295b6b034f5faf60d9bd39df3` |
| `phase7b_mongo_20261126T024839Z.archive.gz` | 98,907 | `6c8f806e708e218ddfab15d78e3aa4b84c1853fed33639168e5d0b5493d186b4` |

The post-change SQL archive was also checked for three expected fictional names. A fresh backup is still required after writes stop at production cutover. `docs/PHASE7B_BACKUP_RESTORATION.md` now explicitly rejects the pre-change archive as a production source and requires verification of the updated names after VPS restoration.

## Reproduction and evidence files

```powershell
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7b1_names_before.json
python scripts/phase7b_backup.py
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.audit_customer_name_reconciliation --output evidence/phase7b1_names_detail_before.json
# Approved once on 2026-11-26, after the verified pre-change backup:
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names --apply
docker compose run --rm --no-deps app python -m scripts.reconcile_demo_customer_names --apply
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.phase7b_snapshot --output evidence/phase7b1_names_after.json
docker compose run --rm --no-deps -v "${PWD}/evidence:/code/evidence" app python -m scripts.audit_customer_name_reconciliation --output evidence/phase7b1_names_detail_after.json --before evidence/phase7b1_names_detail_before.json
python scripts/verify_customer_name_only_change.py evidence/phase7b1_names_before.json evidence/phase7b1_names_after.json evidence/phase7b1_names_comparison.json
```

The named JSON files are redacted counts, schemas and hashes. `phase7b1_names_comparison.json` and `phase7b1_names_detail_after.json` each report `passed: true`. Do not repeat `--apply` for normal verification; the second run above was specifically an idempotency test. The existing script's default invocation is read-only.

## Limitations

The backup archives were checksum-verified but not restored again in this narrow task; the same backup/restore method completed a real isolated restoration rehearsal in Phase 7B. The UI observation covered the customer list, while the full 50-row mapping was verified directly against MariaDB. The teammate's independent loyalty balances were not imported or changed. Atlas was not resynchronised because no MongoDB document changed.
