# Phase 7B backup and restoration rehearsal

This phase created fresh local backups and restored both archives into disposable Docker containers. It did not restore onto a VPS, change operational local/Atlas records, or switch the application connection. Machine-readable evidence is in `evidence/phase7b_*.json`; the two archives and their manifest are in ignored `backups/`. The archives contain real account and review data: do not copy them into Git, Docker images, evidence packages, chat, or shared reports.

## Reproduce the local checks

From the repository root, with Docker available and the existing local volumes intact:

```powershell
docker compose up -d mariadb mongo
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.phase7b_snapshot --output evidence/phase7b_source_before.json
python scripts/phase7b_backup.py
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.phase7b_snapshot --output evidence/phase7b_source_after.json
```

Read the newest `backups/phase7b_manifest_*.json` filename without printing archive contents. Substitute that path below:

```powershell
python scripts/phase7b_restore.py --manifest backups/phase7b_manifest_TIMESTAMP.json --sql-output evidence/phase7b_restored_mariadb.json --mongo-output evidence/phase7b_restored_mongodb.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.migrate_mongo_atlas --mode audit --output evidence/phase7b_atlas_comparison.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.phase7b_atlas_diff --output evidence/phase7b_atlas_diff.json
docker compose run --rm --no-deps --volume "${PWD}:/code" app python -m scripts.phase7b_snapshot --output evidence/phase7b_source_final.json
python scripts/phase7b_verify.py --manifest backups/phase7b_manifest_TIMESTAMP.json
```

The SQL backup uses `mariadb-dump --single-transaction --quick` and includes schema, routines, triggers and events. All 14 source tables were verified as InnoDB, so the transaction-consistent dump is appropriate while schema changes are paused. Concurrent DDL or nontransactional data would invalidate that assumption. The MongoDB backup uses `mongodump --archive --gzip`; it captures collection documents, validators and indexes. The three collections were read while application writes were quiescent; for a final cutover, stop writes before taking fresh backups. SHA-256 checksums protect transfer integrity but are not encryption or proof of authenticity by themselves.

`phase7b_restore.py` creates temporary MariaDB and MongoDB containers on the local Compose network, imports the actual archives, tests SQL views, ranking, auto-increment and constraint enforcement, then deletes only those uniquely named containers and their anonymous volumes. The source containers/volumes and Atlas are not restoration targets. SQL content is hashed from all rows; Mongo fingerprints use sorted canonical Extended JSON, preserving BSON type distinctions and `_id` values. Archive bytes, table/collection counts, SQL primary/foreign/unique/check/index definitions, views and Mongo validators/indexes are compared. The JSON evidence contains hashes and counts, not records or review text.

## Controlled production transfer and import (after separate deployment approval)

1. Freeze local writes for cutover, capture a new read-only source snapshot, create **new** backups with the commands above, and independently recompute each manifest SHA-256 with `Get-FileHash`. The original `phase7b_verify.py` checks the Phase 7B rehearsal snapshots and is **not** a verifier for a new cutover archive. The approved 2026-11-26 local name and email updates intentionally changed 50 `customers.name`, 50 `customers.email`, 50 linked `users.email`, and incremented those users' `session_version` once to revoke old login tokens. The email update's **pre-change** `phase7b_manifest_20261126T025647Z.json` archive is a rollback reference and must not be used as the production source. The **post-email-change** `phase7b_manifest_20261126T025814Z.json` archive contains the latest customer identities and is the current checked reference; any later orders or account changes require a fresh cutover archive. Compare the cutover source to `evidence/customer_emails_snapshot_after.json` and explicitly investigate subsequent differences. Check the source schema and MariaDB version against the approved production image. Make an independent encrypted off-host copy before transfer. Restrict the `backups/` directory and archives to the deployment user; the Windows rehearsal folder is Git/Docker-ignored, but local encryption and ACLs must be verified before treating it as long-term secure storage.
2. On the VPS, create a private staging directory owned by the deployment user. Transfer the SQL archive and manifest through SSH/SCP or SFTP using a pinned host key and an SSH key. For example, from PowerShell, substitute the approved backup name and your own SSH target (no database secret appears in these commands):

   ```powershell
   $target = 'DEPLOY_USER@VPS_HOST'
   $archive = 'backups/phase7b_mariadb_TIMESTAMP.sql'
   $manifest = 'backups/phase7b_manifest_TIMESTAMP.json'
   ssh $target 'umask 077; mkdir -p ~/hawkerflow-staging; chmod 700 ~/hawkerflow-staging'
   scp $archive "${target}:hawkerflow-staging/"
   scp $manifest "${target}:hawkerflow-staging/"
   ssh $target 'chmod 600 ~/hawkerflow-staging/*; sha256sum ~/hawkerflow-staging/*.sql'
   ```

   Compare the remote SHA-256 with the approved manifest before importing. Do not leave a plaintext archive in a web-served or Git directory. The existing rehearsal archive is for testing; cutover needs a fresh archive after writes stop.
3. Prepare `secrets/production_mariadb_root_password`, `secrets/production_mariadb_app_password`, `secrets/production_jwt_secret` and `secrets/mongo_atlas_uri` as in the [Phase 7A guide](PRODUCTION_DEPLOYMENT_READINESS.md). The production Compose file initializes `hawkerflow` and its application user on a **fresh empty** MariaDB volume. On an existing data directory, MariaDB initialization variables do not rotate passwords; perform a deliberate SQL credential rotation and update the mounted file together. Do not recreate a live volume to change a password.
4. Start only the production MariaDB service, verify it is healthy and that `hawkerflow` has zero tables/views, then run `bash deployment/restore_mariadb_backup.sh /private/path/backup.sql EXPECTED_SHA256`. The script checks the checksum and refuses a nonempty target. It imports into the persistent production volume and requires 14 base tables and two views. If import fails partway, stop; investigate or restore into a newly approved empty volume rather than rerunning blindly. Keep the archive until a restore drill has passed.
5. Run read-only row-count, schema, view, index, foreign-key and fingerprint checks against the restored VPS data using the same `phase7b_snapshot.py` method and compare with the **new quiesced cutover source snapshot**, not solely this rehearsal. Confirm that all 50 customer names and linked login emails match the current fictional seed mapping and that generic `Customer N` and `customerN@hawkerflow.local` placeholders are absent; customer IDs, password hashes, points and ledgers must match the approved source. Ensure the MariaDB application user can execute the restored views; their definer account must exist. The rehearsal confirmed this with an isolated `hawkerflow` account. Test auto-increment and constraints only with disposable fixtures on a staging copy, not the operational VPS database.
6. Stop local MongoDB writes and rerun `phase7b_atlas_diff.py` before switching. If counts, fingerprints, validators and indexes still match, no Atlas copy is needed. If local-only documents appear, back up Atlas, inspect every conflict, obtain explicit approval, then use the existing insert-only `scripts.migrate_mongo_atlas` procedure with a fresh local archive. If Atlas-only or same-ID-different-content documents appear, stop and reconcile manually; do not overwrite or delete Atlas documents automatically. Recheck all three collections and 1,000 Yelp records after any approved synchronization.
7. Reset or deactivate inherited demo accounts on the isolated production copy before public access. An active Admin can use the existing account-management password reset and status routes; each password reset increments `session_version` and invalidates old tokens. Establish a unique Admin first and retain at least one active Admin. Keep passwords out of CLI arguments, scripts and reports. Then configure the Atlas secret file, start the app behind Nginx, and require `/api/ready` 200 internally before public cutover.

If deployment fails, leave the local operational databases and their volumes intact. Stop public traffic and the new stack, retain the failed volume for diagnosis, restore from the verified archive into a **separate empty** volume, and rerun schema/content checks before retrying. Changing the app back to local MongoDB does not copy any writes made to Atlas; reconcile them explicitly before fallback. Do not delete or reset either operational database as an automatic rollback step.
